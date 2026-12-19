"""Web front end for the demo: a small API over the tested logic, plus the static page.

    python3 server.py          # then open http://localhost:8600

One person drives the demo, so state lives in this process: fetched files, PO edits, the
change log. POST /api/reset puts everything back to the pre-fetch state for another run.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import subprocess
import sys
import threading
import urllib.request
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

import ask as A
import drivers as D
import logic as L
import normalize as N

HERE = Path(__file__).parent
DATA = HERE / "data"
WEB = HERE / "web"
PORT = 8600
STATUSES = ["Not dispatched", "Appointment not booked", "Appointment booked", "Dispatched", "Delivered"]
LAST_AVAILABLE = date(2026, 12, 18)  # the mock portals hold data up to here

if not (DATA / "sku_map.csv").exists():
    import generate_data

    generate_data.main(DATA)

MASTERS0 = L.load_masters(DATA)
BASE, BASE_REPORTS = N.load_folder(DATA, MASTERS0.sku_map)
LV = D.load_levers(DATA)
NAMES = L.name_of(MASTERS0)


class State:
    def __init__(self):
        self.reset()

    def reset(self):
        self.fetched: dict[str, bytes] = {}
        self.uploaded: dict[str, bytes] = {}
        self.po_status: dict[str, str] = {}
        self.ads_paused: dict[tuple, str] = {}
        self.audit: list[dict] = []
        self.fetch_log: list[dict] = []
        self.min_shelf = 60
        self.broken = False
        self._cache_key = None
        self._cache = None


S = State()
LOCK = threading.Lock()
_FX_CACHE: dict[str, D.Effects] = {}
_PORTAL_URL: str | None = None


def portal_url() -> str:
    global _PORTAL_URL
    if _PORTAL_URL is None:
        import mock_portal

        _PORTAL_URL = mock_portal.start()
    return _PORTAL_URL


# ---------------------------------------------------------------- computing the views
def _digest(files: dict[str, bytes]) -> tuple:
    return tuple(sorted((name, hashlib.sha256(data).hexdigest()) for name, data in files.items()))


def compute():
    """Everything the screens need, recomputed only when the inputs change."""
    # Key on what is in each file, not only its name: a corrected file re-sent under the
    # same name must be read again, never served from the old result.
    key = (_digest(S.fetched), _digest(S.uploaded), tuple(sorted(S.po_status.items())), S.min_shelf)
    if S._cache_key == key:
        return S._cache
    L.MIN_SHELF_DAYS = S.min_shelf
    files = list(S.fetched.items()) + list(S.uploaded.items())
    reports, sales = list(BASE_REPORTS), BASE
    new_reports = []
    if files:
        srcs = []
        for name, data in files:
            b = io.BytesIO(data)
            b.name = name
            srcs.append(b)
        new, new_reports = N.read_many(srcs, MASTERS0.sku_map, reference=BASE["date"].max())
        reports += new_reports
        if len(new):
            sales = N.combine([BASE, new])
    m = L.Masters(MASTERS0.sku_map, MASTERS0.warehouse, MASTERS0.pos.copy(), MASTERS0.params)
    for po_id, status in S.po_status.items():
        m.pos.loc[m.pos["po_id"] == po_id, "status"] = status
    alerts = L.all_alerts(sales, m, LV.ads, LV.ranks)
    plan = L.production_plan(sales, m)
    message = L.morning_message(sales, m, alerts, plan)
    fx_key = int(pd.util.hash_pandas_object(sales, index=False).sum())
    if fx_key not in _FX_CACHE:
        _FX_CACHE[fx_key] = D.fit(sales, LV)
    S._cache_key = key
    S._cache = {"sales": sales, "masters": m, "reports": reports, "new_reports": new_reports, "alerts": alerts,
                "plan": plan, "message": message, "fx": _FX_CACHE[fx_key]}
    return S._cache


def clean(v):
    """JSON-safe values: numpy scalars, timestamps, NaN and infinity."""
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (pd.Timestamp, datetime, date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def records(df: pd.DataFrame) -> list[dict]:
    return [clean(r) for r in df.to_dict("records")]


def alert_rows(c) -> list[dict]:
    out = []
    for r in c["alerts"].to_dict("records"):
        key = (r["internal_code"], r["platform"], r["city"])
        po = (r.get("_po") or [None])[0] if isinstance(r.get("_po"), list) else None
        po_status = None
        if po:
            row = c["masters"].pos[c["masters"].pos["po_id"] == po]
            po_status = row["status"].iloc[0] if len(row) else None
        out.append(clean({
            "type": r["type"], "product": r["product"], "code": r["internal_code"], "platform": r["platform"],
            "city": r["city"], "what": r["what is wrong"], "action": r["suggested action"],
            "at_risk": r["₹ at risk"], "lost": r.get("_lost", 0), "po": po, "po_status": po_status,
            "ads_running": "ads still running" in r["what is wrong"],
            "ads_paused": S.ads_paused.get(key),
            "id": "|".join(key) + (f"|{po}" if po else ""),
        }))
    return out


def portal_status(c) -> list[dict]:
    st = c["sales"].groupby("platform").agg(rows=("units", "size"), latest=("date", "max"))
    rejected = {r.platform for r in c["new_reports"] if r.error}
    out = []
    for plat in N.PORTALS:
        has = plat in st.index
        out.append({"platform": plat, "rows": int(st.loc[plat, "rows"]) if has else 0,
                    "latest": st.loc[plat, "latest"].strftime("%Y-%m-%d") if has else None,
                    "rejected": plat in rejected})
    return out


def health(c) -> dict:
    reps = c["reports"]
    return {"errors": [r.error for r in reps if r.error],
            "unmapped": sorted({x for r in reps for x in r.unmapped_codes}),
            "bad_dates": int(sum(r.bad_dates for r in reps)),
            "unknown_cities": sorted({x for r in reps for x in r.unknown_cities}),
            "bad_numbers": int(sum(r.bad_numbers for r in reps)),
            "merged_rows": int(sum(r.merged_rows for r in reps))}


def fetched_files(c) -> list[dict]:
    rows = []
    for r in c["new_reports"]:
        if r.file in S.fetched or r.file in S.uploaded:
            rows.append(clean({"file": r.file, "platform": r.platform or "?", "rows": r.rows,
                               "latest": r.latest, "ok": not r.error, "error": r.error,
                               "notes": [] if r.error else r.notes(),
                               "source": "robot" if r.file in S.fetched else "upload"}))
    return rows


# ---------------------------------------------------------------- the API
app = FastAPI(title="Lickles ops demo")


@app.get("/api/state")
def state():
    with LOCK:
        c = compute()
        sales, m = c["sales"], c["masters"]
        yday = sales["date"].max()
        y = sales[sales["date"] == yday]
        last = L.latest_stock(sales)
        open_pos = m.pos[m.pos["status"] != "Delivered"].sort_values("po_id")
        plan = c["plan"]
        return clean({
            "today": L.as_of(sales), "data_to": yday, "first_date": BASE["date"].min(),
            "last_available": LAST_AVAILABLE, "base_to": BASE["date"].max(),
            "kpis": {"units": int(y["units"].sum()), "value": float(y["sales_value"].sum()),
                     "out_now": int((last["closing_stock"] <= 0).sum()),
                     "lost_30d": float(L.lost_sales_30d(sales, m))},
            "alerts": alert_rows(c), "message": c["message"],
            "plan": records(plan[[col for col in plan.columns if not col.startswith("_")]]),
            "portals": portal_status(c), "health": health(c), "files": fetched_files(c),
            "open_pos": records(open_pos[["po_id", "platform", "city", "internal_code", "qty", "expected_delivery",
                                          "po_expiry", "status"]].assign(product=open_pos["internal_code"].map(NAMES))),
            "statuses": STATUSES, "audit": S.audit[::-1], "fetch_log": S.fetch_log,
            "min_shelf": S.min_shelf, "broken": S.broken, "cities": sorted(sales["city"].unique()),
            "platforms": list(N.PORTALS),
        })


@app.get("/api/today")
def today(city: str = "All cities"):
    with LOCK:
        c = compute()
        sales = c["sales"]
        yday = sales["date"].max()
        d = sales[sales["date"] == yday]
        if city != "All cities":
            d = d[d["city"] == city]
        units = d.pivot_table(index="product", columns="platform", values="units", aggfunc="sum", fill_value=0)
        zero = d.assign(z=d["closing_stock"] <= 0).pivot_table(index="product", columns="platform", values="z",
                                                              aggfunc="any", fill_value=False)
        cols = [p for p in N.PORTALS if p in units.columns]
        rows = [{"product": p, "cells": [{"units": int(units.loc[p, col]),
                                          "out": bool(zero.loc[p, col]) if p in zero.index and col in zero.columns else False}
                                         for col in cols], "total": int(units.loc[p, cols].sum())}
                for p in units.sort_values(by=cols, ascending=False).index]
        rows.sort(key=lambda r: -r["total"])
        recent = sales[sales["date"] > yday - pd.Timedelta(days=30)]
        if city != "All cities":
            recent = recent[recent["city"] == city]
        series = recent.pivot_table(index="date", columns="platform", values="units", aggfunc="sum").fillna(0)
        return clean({"platforms": cols, "rows": rows, "date": yday,
                      "series": {"dates": [d.strftime("%Y-%m-%d") for d in series.index],
                                 "lines": {p: [int(v) for v in series[p]] for p in N.PORTALS if p in series}}})


@app.post("/api/po")
async def set_po(req: Request):
    body = await req.json()
    po_id, status = body["po_id"], body["status"]
    if status not in STATUSES:
        raise HTTPException(400, "Unknown status")
    with LOCK:
        row = MASTERS0.pos[MASTERS0.pos["po_id"] == po_id]
        if row.empty:
            raise HTTPException(404, "Unknown PO")
        old = S.po_status.get(po_id, row["status"].iloc[0])
        if old != status:
            S.po_status[po_id] = status
            S.audit.append({"time": datetime.now().strftime("%H:%M"), "what": f"PO {po_id}",
                            "change": f"{old} → {status}", "by": "you (demo)"})
    return {"ok": True}


@app.post("/api/pause-ads")
async def pause_ads(req: Request):
    b = await req.json()
    key = (b["code"], b["platform"], b["city"])
    with LOCK:
        if key not in S.ads_paused:
            S.ads_paused[key] = datetime.now().strftime("%H:%M")
            S.audit.append({"time": S.ads_paused[key], "what": f"Ads, {NAMES[key[0]]}, {key[1]} {key[2]}",
                            "change": "Pause requested", "by": "you (demo)"})
    return {"ok": True}


@app.post("/api/settings")
async def settings(req: Request):
    b = await req.json()
    with LOCK:
        S.min_shelf = int(min(150, max(15, b.get("min_shelf", S.min_shelf))))
    return {"ok": True}


@app.post("/api/reset")
def reset():
    with LOCK:
        S.reset()
    try:
        urllib.request.urlopen(f"{portal_url()}/_admin/break?slug=zepto&on=0", timeout=2).read()
    except Exception:
        pass
    return {"ok": True}


@app.post("/api/clear-files")
def clear_files():
    with LOCK:
        S.fetched, S.uploaded = {}, {}
    return {"ok": True}


@app.post("/api/upload")
async def upload(req: Request, name: str):
    data = await req.body()
    if not name.lower().endswith(".csv"):
        raise HTTPException(400, "Only CSV exports")
    with LOCK:
        S.uploaded[Path(name).name] = data
    return {"ok": True}


@app.post("/api/broken")
async def broken(req: Request):
    on = bool((await req.json()).get("on"))
    S.broken = on
    urllib.request.urlopen(f"{portal_url()}/_admin/break?slug=zepto&on={int(on)}", timeout=2).read()
    return {"ok": True}


@app.get("/api/fetch")
def fetch(start: str, end: str, portals: str = "", show: int = 0):
    """Runs the robot and streams its progress as server-sent events."""
    import mock_portal

    base_url = portal_url()
    wanted = [p for p in portals.split(",") if p]
    slugs = [s for s, n in mock_portal.SLUGS.items() if not wanted or n in wanted]
    cmd = [sys.executable, str(HERE / "fetcher.py"), "--from", start, "--to", end, "--base-url", base_url,
           "--portals", *slugs] + (["--show-browser"] if show else [])

    def stream():
        results = []
        proc = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "ok" in ev:
                results.append(ev)
            yield f"data: {json.dumps(ev)}\n\n"
        proc.wait()
        got = [r for r in results if r["ok"]]
        checked = []
        with LOCK:
            for r in got:
                p = Path(r["file"])
                _, check = N.read_many([p], MASTERS0.sku_map, reference=BASE["date"].max())
                # A file that fails the checks never replaces a good one; it's kept to show the error.
                bad = bool(check[0].error)
                name = p.name.replace(".csv", "_REJECTED.csv") if bad else p.name
                S.fetched[name] = p.read_bytes()
                checked.append({"portal": r["portal"], "ok": not bad, "error": check[0].error, "rows": check[0].rows})
            S.fetch_log.insert(0, {"time": datetime.now().strftime("%H:%M"), "dates": f"{start} to {end}",
                                   "ok": sum(c["ok"] for c in checked), "of": len(slugs)})
        yield f"data: {json.dumps({'done': True, 'checked': checked, 'of': len(slugs)})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/api/grow")
def grow():
    with LOCK:
        c = compute()
        sales, fx = c["sales"], c["fx"]
        curve = D.rank_curve(sales, LV)
        dip = D.post_stockout_dip(sales, LV)
        opps = D.opportunities(sales, LV, fx)
        best = opps.iloc[0] if len(opps) else None
        import generate_data as G

        return clean({
            "curve": records(curve),
            "stats": {"top2": int(curve.loc[0, "sales index"]) - 100,
                      "discount10": (math.exp(fx.discount_coef * 0.10) - 1) * 100,
                      "ads1000": -fx.ad_rank_k * math.log1p(10),
                      "dip": (dip - 1) * 100},
            "opportunities": [dict(clean({k: v for k, v in r.items() if not k.startswith("_")}),
                                   key=list(r["_key"]), discount=r["_discount"], spend=r["_spend"])
                              for r in opps.to_dict("records")],
            "default": {"key": list(best["_key"]), "discount": best["_discount"], "spend": best["_spend"]}
            if best is not None else None,
            "products": [{"code": k, "name": v} for k, v in NAMES.items()],
            "platforms": list(N.PORTALS), "cities": sorted(sales["city"].unique()),
            "truth": [
                {"effect": "Search position (elasticity)", "planted": G.RANK_ELASTICITY, "found": fx.rank_elasticity},
                {"effect": "Discount (per 100%)", "planted": G.DISCOUNT_COEF, "found": fx.discount_coef},
                {"effect": "Diwali week", "planted": 1.5, "found": fx.festival.get("Diwali week")},
                {"effect": "Ads, places per log step", "planted": -G.AD_RANK_K, "found": fx.ad_rank_k}],
        })


@app.post("/api/whatif")
async def whatif(req: Request):
    b = await req.json()
    key = (b["code"], b["platform"], b["city"])
    with LOCK:
        c = compute()
        sales, fx, plan = c["sales"], c["fx"], c["plan"]
        base = D.baseline(sales, LV, key)
        w0 = D.waterfall(LV, key[0], key[1], base["discount"])
        out = {"base": base, "defaults": {"cogs": w0["cogs"], "margin": w0["platform_margin_pct"],
                                          "discount": base["discount"], "spend": base["spend"]}}
        if base["units"] <= 0 or math.isnan(base["rank"]):
            out["error"] = "Not enough in-stock days for this item to estimate anything."
            return clean(out)
        disc = float(b.get("discount", base["discount"]))
        spend = float(b.get("spend", base["spend"]))
        cogs = float(b["cogs"]) if b.get("cogs") is not None else None
        margin = float(b["margin"]) if b.get("margin") is not None else None
        sc = D.scenario(fx, LV, key, base, disc, spend, cogs, margin)
        row = plan[plan["internal_code"] == key[0]]
        out.update(sc)
        out["plan_suggestion"] = row["suggestion"].iloc[0] if len(row) else None
        out["product"] = NAMES[key[0]]
        return clean(out)


@app.get("/api/questions")
def questions():
    return list(A.QUESTIONS)


@app.get("/api/ask")
def ask(q: str):
    if q not in A.QUESTIONS:
        raise HTTPException(404, "Unknown question")
    with LOCK:
        c = compute()
        text, table, sql = A.QUESTIONS[q](c["sales"], c["masters"], LV, c["plan"])
        return clean({"question": q, "text": text, "columns": list(map(str, table.columns)),
                      "rows": [[clean(v) for v in r] for r in table.itertuples(index=False)], "sql": sql})


@app.get("/api/excel")
def excel():
    with LOCK:
        c = compute()
        sales = c["sales"]
        y = sales[sales["date"] == sales["date"].max()]
        units = y.pivot_table(index="product", columns="platform", values="units", aggfunc="sum", fill_value=0)
        pub = lambda df: df[[col for col in df.columns if not col.startswith("_") and col != "internal_code"]]
        data = L.workbook({"Today": units.reset_index(), "Alerts": pub(c["alerts"]), "Production plan": pub(c["plan"])})
        name = f"ops_view_{L.as_of(sales):%Y-%m-%d}.xlsx"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/")
def index():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-store"})


app.mount("/", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    portal_url()
    print(f"Open http://localhost:{PORT}")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
