"""Alerts, demand estimate and production suggestion.

Pure functions on pandas tables, no Streamlit. All numbers come from
ordinary arithmetic on the clean sales table, never from an LLM.
"""
from __future__ import annotations

import io
import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SERIES = ["internal_code", "platform", "city"]
LOW_COVER_DAYS = 3
MIN_SHELF_DAYS = 60      # assumption: platforms reject stock with less shelf life left (app setting)
PO_EXPIRY_WARN_DAYS = 3
BUFFER = 0.25
DO_NOT_PRODUCE_COVER = 45
HORIZON = 14
OPEN_ON_TRACK = {"Dispatched", "Appointment booked"}
CLOSED = {"Delivered"}


@dataclass
class Masters:
    sku_map: pd.DataFrame
    warehouse: pd.DataFrame
    pos: pd.DataFrame
    params: pd.DataFrame


def load_masters(folder: Path) -> Masters:
    folder = Path(folder)
    wh = pd.read_csv(folder / "warehouse_stock.csv", parse_dates=["mfg_date", "expiry_date"])
    pos = pd.read_csv(folder / "purchase_orders.csv", parse_dates=["po_date", "expected_delivery", "po_expiry"],
                      dtype={"invoice_no": str})
    params = pd.read_csv(folder / "production_params.csv", parse_dates=["in_production_ready_date"])
    sku = pd.read_csv(folder / "sku_map.csv", dtype=str)
    sku["mrp"] = sku["mrp"].astype(float)
    return Masters(sku, wh, pos, params)


# ---------- basics ----------

def as_of(sales: pd.DataFrame) -> pd.Timestamp:
    """'Today' is the day after the latest data."""
    return sales["date"].max() + pd.Timedelta(days=1)


def with_flags(sales: pd.DataFrame) -> pd.DataFrame:
    """Add stockout flags.

    sold_out: closing stock was 0, so that day's sales understate demand.
    fully_out: nothing on the shelf at all that day.
    """
    df = sales.copy()
    df["sold_out"] = df["closing_stock"] <= 0
    df["fully_out"] = df["sold_out"] & (df["units"] == 0)
    return df


def daily_rate(sales: pd.DataFrame, days: int = 14) -> pd.DataFrame:
    """Average daily sales per series over its last `days` in-stock days."""
    df = with_flags(sales)
    ok = df[~df["sold_out"]].sort_values("date")
    rate = ok.groupby(SERIES).tail(days).groupby(SERIES)["units"].mean().rename("rate")
    return rate.reset_index()


def mrp_of(m: Masters) -> dict:
    return dict(zip(m.sku_map["internal_code"], m.sku_map["mrp"]))


def name_of(m: Masters) -> dict:
    return dict(zip(m.sku_map["internal_code"], m.sku_map["product_name"]))


def latest_stock(sales: pd.DataFrame) -> pd.DataFrame:
    last = sales.sort_values("date").groupby(SERIES).tail(1)
    return last[SERIES + ["closing_stock", "date"]]


def days_out(sales: pd.DataFrame) -> pd.DataFrame:
    """Consecutive fully-out days at the end of each series."""
    df = with_flags(sales).sort_values("date")

    def trailing(s: pd.Series) -> int:
        n = 0
        for v in reversed(s.tolist()):
            if not v:
                break
            n += 1
        return n

    return df.groupby(SERIES)["fully_out"].apply(trailing).rename("days_out").reset_index()


def usable_warehouse(m: Masters, today: pd.Timestamp) -> pd.DataFrame:
    wh = m.warehouse.copy()
    wh["days_left"] = (wh["expiry_date"] - today).dt.days
    return wh[wh["days_left"] > MIN_SHELF_DAYS].groupby("internal_code")["qty"].sum().rename("wh_qty").reset_index()


# ---------- alerts ----------

def _series_mask(df: pd.DataFrame, r) -> pd.Series:
    return (df["internal_code"] == r.internal_code) & (df["platform"] == r.platform) & (df["city"] == r.city)


def low_stock_alerts(sales: pd.DataFrame, m: Masters, ads: pd.DataFrame | None = None,
                     ranks: pd.DataFrame | None = None) -> pd.DataFrame:
    """ads / ranks are optional: date, platform, city, internal_code + ad_spend / rank."""
    today = as_of(sales)
    st = latest_stock(sales).merge(daily_rate(sales), on=SERIES, how="left").merge(days_out(sales), on=SERIES)
    st["rate"] = st["rate"].fillna(0)
    st["cover"] = st["closing_stock"] / st["rate"].where(st["rate"] > 0)
    st = st[(st["closing_stock"] <= 0) | (st["cover"] < LOW_COVER_DAYS)]

    pos = m.pos[~m.pos["status"].isin(CLOSED)]
    wh = usable_warehouse(m, today).set_index("internal_code")["wh_qty"]
    mrp, names = mrp_of(m), name_of(m)
    rows = []
    for r in st.itertuples():
        open_po = pos[(pos["internal_code"] == r.internal_code) & (pos["platform"] == r.platform) & (pos["city"] == r.city)]
        if r.closing_stock > 0:
            arrives_in_time = open_po["expected_delivery"] <= today + pd.Timedelta(days=float(r.cover))
            if (open_po["status"].isin(OPEN_ON_TRACK) & arrives_in_time).any():
                continue  # an incoming PO lands before the shelf runs out
        stuck = open_po[~open_po["status"].isin(OPEN_ON_TRACK)]
        coming = open_po[open_po["status"].isin(OPEN_ON_TRACK)]
        wh_qty = int(wh.get(r.internal_code, 0))
        price = mrp[r.internal_code]
        if r.closing_stock <= 0:
            n = max(int(r.days_out), 1)
            what = f"Out of stock {n} day{'s' if n > 1 else ''}"
            if ranks is not None:
                rk = ranks[_series_mask(ranks, r) & ranks["rank"].notna() & (ranks["date"] < today)]
                if len(rk):
                    what += f"; hidden from search (was #{int(rk.sort_values('date')['rank'].iloc[-1])})"
            if ads is not None:
                ad = ads[_series_mask(ads, r) & (ads["date"] > today - pd.Timedelta(days=n + 1)) & (ads["date"] < today)]
                waste = float(ad["ad_spend"].sum())
                if waste > 0:
                    what += f"; ads still running, ₹{waste:,.0f} spent on an empty shelf"
            lost_so_far = r.rate * price * n
            at_risk = r.rate * price * (n + HORIZON)
        else:
            what = f"{int(r.closing_stock)} left, about {r.cover:.1f} days of cover"
            lost_so_far = 0.0
            at_risk = r.rate * price * max(HORIZON - r.cover, 0)
        action = []
        if r.closing_stock <= 0 and ads is not None and "empty shelf" in what:
            action.append("pause ads for this item now")
        if wh_qty:
            action.append(f"{wh_qty:,} units in warehouse")
        if len(stuck):
            po = stuck.sort_values("expected_delivery").iloc[0]
            late = (today - po["expected_delivery"]).days
            due = f"was due {po['expected_delivery']:%d %b}, {po['status'].lower()}" if late > 0 else po["status"].lower()
            action.append(f"dispatch against PO {po['po_id']} ({due})")
        elif len(coming):
            po = coming.sort_values("expected_delivery").iloc[0]
            action.append(f"PO {po['po_id']} on its way ({po['status'].lower()}, due {po['expected_delivery']:%d %b})")
        elif wh_qty:
            action.append("dispatch now")
        else:
            action.append("no warehouse stock: check production")
        rows.append({
            "type": "Low stock", "product": names[r.internal_code], "internal_code": r.internal_code,
            "platform": r.platform, "city": r.city, "what is wrong": what,
            "suggested action": (lambda t: t[:1].upper() + t[1:])(", ".join(action)), "₹ at risk": round(at_risk),
            "_lost": round(lost_so_far), "_po": stuck["po_id"].tolist(),
        })
    return pd.DataFrame(rows)


def expiry_alerts(sales: pd.DataFrame, m: Masters) -> pd.DataFrame:
    """Batches that won't leave the warehouse before they drop under the
    platforms' minimum shelf life, at the current sales rate (first expiry, first out)."""
    today = as_of(sales)
    rate = daily_rate(sales).groupby("internal_code")["rate"].sum()
    plat_stock = latest_stock(sales).groupby("internal_code")["closing_stock"].sum()
    mrp, names = mrp_of(m), name_of(m)
    rows = []
    for code, batches in m.warehouse.sort_values("expiry_date").groupby("internal_code"):
        ahead = float(plat_stock.get(code, 0))
        r = float(rate.get(code, 0)) or 1e-9
        for b in batches.itertuples():
            days_left = (b.expiry_date - today).days
            sellable_days = max(days_left - MIN_SHELF_DAYS, 0)
            unsold = min(b.qty, max(ahead + b.qty - r * sellable_days, 0))
            weeks = (ahead + b.qty) / r / 7
            # Only the units that do ship stand in front of later batches. Units past the
            # cut-off can't go to the platforms, so they must not delay the next batch.
            ahead += b.qty - unsold
            if unsold <= 0:
                continue
            if days_left <= MIN_SHELF_DAYS:
                what = (f"Batch {b.batch_id}, {b.qty:,} units, {days_left} days of shelf life left: "
                        f"under the {MIN_SHELF_DAYS}-day minimum platforms accept (setting)")
            else:
                what = (f"Batch {b.batch_id}, {b.qty:,} units, {days_left} days left; about {int(unsold):,} "
                        f"won't sell before the {MIN_SHELF_DAYS}-day cut-off (about {weeks:.0f} weeks to clear at this rate)")
            rows.append({
                "type": "Near expiry", "product": names[code], "internal_code": code,
                "platform": "Warehouse", "city": "All", "what is wrong": what,
                "suggested action": "Push to the fastest platform or run a discount; ask platforms if they take short-dated stock",
                "₹ at risk": round(unsold * mrp[code]), "_lost": 0, "_po": [],
            })
    return pd.DataFrame(rows)


def po_alerts(sales: pd.DataFrame, m: Masters) -> pd.DataFrame:
    today = as_of(sales)
    pos = m.pos[~m.pos["status"].isin(CLOSED)].copy()
    late = (pos["expected_delivery"] < today) & (pos["status"] != "Dispatched")
    expiring = ((pos["po_expiry"] - today).dt.days <= PO_EXPIRY_WARN_DAYS) & ~pos["status"].isin(OPEN_ON_TRACK)
    pos = pos[late | expiring]
    mrp, names = mrp_of(m), name_of(m)
    rows = []
    for p in pos.itertuples():
        left = (p.po_expiry - today).days
        if p.expected_delivery < today:
            what = f"PO {p.po_id}, {p.qty:,} units, was due {p.expected_delivery:%d %b}: {p.status.lower()}"
        else:
            what = f"PO {p.po_id}, {p.qty:,} units, expires in {left} day{'s' if left != 1 else ''}: {p.status.lower()}"
        rows.append({
            "type": "PO at risk", "product": names[p.internal_code], "internal_code": p.internal_code,
            "platform": p.platform, "city": p.city, "what is wrong": what,
            "suggested action": "Book the delivery appointment today" if "appointment" in p.status.lower() else "Dispatch today or ask the platform to extend the PO",
            "₹ at risk": round(p.qty * mrp[p.internal_code]), "_lost": 0, "_po": [p.po_id],
        })
    return pd.DataFrame(rows)


def all_alerts(sales: pd.DataFrame, m: Masters, ads: pd.DataFrame | None = None,
               ranks: pd.DataFrame | None = None) -> pd.DataFrame:
    low = low_stock_alerts(sales, m, ads, ranks)
    po = po_alerts(sales, m)
    # A PO already named in a stockout alert's action isn't repeated as its own row.
    folded = {p for lst in low.get("_po", pd.Series(dtype=object)) for p in lst} if len(low) else set()
    if len(po) and folded:
        po = po[~po["_po"].apply(lambda l: bool(set(l) & folded))]
    out = pd.concat([low, expiry_alerts(sales, m), po], ignore_index=True)
    if out.empty:
        return out
    return out.sort_values("₹ at risk", ascending=False, kind="stable").reset_index(drop=True)


def morning_message(sales: pd.DataFrame, m: Masters, alerts: pd.DataFrame, plan: pd.DataFrame, top: int = 5) -> str:
    today = as_of(sales)
    yday = sales[sales["date"] == sales["date"].max()]
    lines = [
        f"Morning summary, {today:%a %d %b} (sample data)",
        "",
        f"Sold yesterday: {int(yday['units'].sum()):,} units, ₹{yday['sales_value'].sum() / 1e5:.2f} lakh "
        f"across {yday['platform'].nunique()} platforms",
        "",
        "Needs action today",
    ]
    for n, (_, a) in enumerate(alerts.head(top).iterrows(), 1):
        where = f"{a['platform']}, {a['city']}" if a["platform"] != "Warehouse" else "warehouse"
        label = "OUT OF STOCK" if str(a["what is wrong"]).startswith("Out of stock") else a["type"].upper()
        lines.append(f"{n}. {label}: {a['product']}, {where}.")
        lines.append(f"   {a['what is wrong']}. {a['suggested action']}.")
        if a["_lost"]:
            lines.append(f"   About ₹{int(a['_lost']):,} in sales lost so far.")
    soon = plan["_start"].notna() & (plan["_start"] <= today + pd.Timedelta(days=7))
    make = plan[soon | plan["suggestion"].str.startswith("Do not")]
    if len(make):
        lines += ["", "This week's production"]
        lines += [f"- {r.product}: {r.suggestion[0].lower() + r.suggestion[1:]}" for r in make.itertuples()]
    return "\n".join(lines)


# ---------- demand and production ----------

def series_forecast(sales: pd.DataFrame, lookback: int = 28, horizon: int = HORIZON) -> pd.DataFrame:
    """Next-`horizon`-day demand per series.

    Average sales for each weekday over the last `lookback` days, leaving out
    sold-out days (their sales understate demand), then projected forward.
    """
    today = as_of(sales)
    df = with_flags(sales)
    df = df[(df["date"] >= today - pd.Timedelta(days=lookback)) & ~df["sold_out"]].copy()
    df["wd"] = df["date"].dt.weekday
    by_wd = df.groupby(SERIES + ["wd"])["units"].mean()
    overall = df.groupby(SERIES)["units"].mean()
    future_wd = [(today + pd.Timedelta(days=k)).weekday() for k in range(horizon)]
    rows = []
    for key, mean in overall.items():
        total = sum(by_wd.get(key + (wd,), mean) for wd in future_wd)
        rows.append(dict(zip(SERIES, key), demand=total))
    return pd.DataFrame(rows)


def production_plan(sales: pd.DataFrame, m: Masters) -> pd.DataFrame:
    today = as_of(sales)
    fc = series_forecast(sales).groupby("internal_code")["demand"].sum()
    plat = latest_stock(sales).groupby("internal_code")["closing_stock"].sum()
    wh = usable_warehouse(m, today).set_index("internal_code")["wh_qty"]
    params = m.params.set_index("internal_code")
    names = name_of(m)

    flags = with_flags(sales)
    ok = flags[~flags["sold_out"]]
    rows = []
    for code in m.sku_map["internal_code"]:
        p = params.loc[code]
        demand = float(fc.get(code, 0))
        buffer = BUFFER * demand
        in_prod = int(p["in_production_qty"])
        available = int(plat.get(code, 0)) + int(wh.get(code, 0)) + in_prod
        gap = demand + buffer - available
        rate = demand / HORIZON if demand else 0.0
        cover = available / rate if rate else float("inf")
        lead = int(p["lead_time_days"])

        # Trend: last 14 days vs the 14 before, in-stock days only, all series summed per day.
        d = ok[ok["internal_code"] == code].groupby("date")["units"].sum()
        recent = d[d.index >= today - pd.Timedelta(days=14)].mean()
        prior = d[(d.index < today - pd.Timedelta(days=14)) & (d.index >= today - pd.Timedelta(days=28))].mean()
        change = (recent / prior - 1) if prior else 0.0
        trend = " and rising" if change > 0.08 else " and slowing" if change < -0.08 else ""

        start = None
        if cover > DO_NOT_PRODUCE_COVER:
            suggestion = f"Do not produce, {cover:.0f} days of stock"
        elif gap > 0:
            n = math.ceil(gap / p["batch_size"])
            start = today + pd.Timedelta(days=max(int(cover) - lead, 0))
            suggestion = f"Make {n} batch{'es' if n > 1 else ''} ({n * int(p['batch_size']):,} units), start by {start:%d %b}"
        else:
            suggestion = "No action"
        why = f"Selling about {rate:,.0f} a day{trend}, {cover:.0f} days of total cover, a batch takes {lead} days"
        if in_prod:
            why += f"; {in_prod:,} already in production"
        rows.append({
            "product": names[code], "internal_code": code,
            "demand, next 14 days": round(demand), "safety buffer": round(buffer),
            "stock available": available, "gap": round(gap), "suggestion": suggestion, "why": why,
            "_start": start,
        })
    return pd.DataFrame(rows)


def lost_sales_30d(sales: pd.DataFrame, m: Masters) -> float:
    """Estimated ₹ lost to stockouts in the last 30 days.

    Uses each series' in-stock rate as the estimate of demand on sold-out days.
    """
    today = as_of(sales)
    df = with_flags(sales)
    df = df[df["date"] >= today - pd.Timedelta(days=30)]
    rate = daily_rate(sales, days=28)
    df = df[df["sold_out"]].merge(rate, on=SERIES, how="left")
    short = (df["rate"].fillna(0) - df["units"]).clip(lower=0)
    return float((short * df["internal_code"].map(mrp_of(m))).sum())


def workbook(sheets: dict[str, pd.DataFrame]) -> bytes:
    """One .xlsx with a sheet per table, columns sized to fit."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col[:50])
                ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 10), 70)
    return buf.getvalue()
