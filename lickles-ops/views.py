"""What each tab shows, built from the engine. The server and the search bar
both call these, so a number is worked out in one place only."""
from __future__ import annotations

import calendar
from datetime import date, timedelta

import config
from engine import materials as M
from engine import plan as P
from engine import status as St
from engine import tracker as T
from store import Store


def _d(x):
    return x.isoformat() if x is not None else None


def state_view(store: Store) -> dict:
    b = store.book
    return {
        "data_from": _d(store.first), "data_through": _d(store.latest),
        "rows": int(len(store.rows)), "units": int(store.rows["qty_sold"].sum()),
        "sheet_plan_through": _d(max(b.sales_tab["date"])),
        "held_back_days": sorted({d.isoformat() for d in store.held["date"]}),
        "months": [{"year": y, "month": m, "name": f"{calendar.month_name[m]} {y}"} for y, m in T.months(store.rows)],
        "skus": [{"item_id": s.item_id, "short": s.short, "name": s.name, "label": s.label,
                  "flavour": s.flavour, "product": s.product} for s in b.skus],
        "flavours": [r["flavour"] for r in b.recipes["chips"]],
        "defaults": {"target": b.target, "case_size": b.case_size, "pack_g": b.pack_g, "loss": b.loss,
                     "pouches_per_kg": b.pi_yield},
        "sources": b.sources, "batches": store.batches, "version": store.version,
        "legend": St.LEGEND, "thresholds": St.THRESHOLDS, "blinkit_mode": config.blinkit_mode(),
    }


def portal_view(store: Store, today: date | None = None) -> dict:
    """Blinkit stock on hand and open POs, from the latest files of each.
    Days of cover = stock on hand (frontend + backend, all facilities) divided by
    the item's average units a day over the last 14 days of sales in the app."""
    today = today or date.today()
    out: dict = {"stock": None, "po": None}
    b = store.book
    if store.stock:
        rows = store.stock["rows"]
        win = St.THRESHOLDS["cover_window_days"]
        start = store.latest - timedelta(days=win - 1)
        recent = store.rows[store.rows["date"] >= start].groupby("item_id")["qty_sold"].sum()
        items = []
        for item_id, g in rows.groupby("item_id"):
            sku = next((x for x in b.skus if x.item_id == item_id), None)
            front, back = int(g["frontend_qty"].sum()), int(g["backend_qty"].sum())
            per_day = float(recent.get(item_id, 0)) / win
            days = (front + back) / per_day if per_day > 0 else None
            items.append({"item_id": int(item_id), "label": sku.label if sku else str(item_id),
                          "frontend": front, "backend": back, "total": front + back,
                          "facilities": int(g["facility"].nunique()),
                          "per_day": round(per_day, 2), "days": round(days, 1) if days is not None else None,
                          "status": St.cover(days)})
        missing = [x.label for x in b.skus if x.item_id not in set(rows["item_id"])]
        items.sort(key=lambda r: (r["days"] is None, r["days"] if r["days"] is not None else 0))
        out["stock"] = {"when": store.stock["when"], "file": store.stock["file"], "source": store.stock["source"],
                        "window": {"from": _d(start), "to": _d(store.latest), "days": win},
                        "rows": items, "not_in_file": missing}
    if store.po:
        pos = store.po["rows"]
        open_rows = []
        for r in pos[pos["open"]].to_dict("records"):
            left = (r["expiry_date"] - today).days
            open_rows.append({"po_number": r["po_number"], "facility": r["facility"], "status": r["status"],
                              "order_date": _d(r["order_date"]) if r["order_date"] is not None else None,
                              "expiry_date": _d(r["expiry_date"]), "days_left": left,
                              "qty": int(r["po_qty"]), "value": None if r["po_value"] != r["po_value"] else float(r["po_value"]),
                              "lines": int(r["lines"]), "status_light": St.po_expiry(left)})
        open_rows.sort(key=lambda r: r["days_left"])
        out["po"] = {"when": store.po["when"], "file": store.po["file"], "source": store.po["source"],
                     "total": int(len(pos)), "open": open_rows,
                     "statuses": {str(k): int(v) for k, v in pos["status"].value_counts().items()}}
    return out


def tracker_view(store: Store, year: int | None = None, month: int | None = None) -> dict:
    b = store.book
    if not year or not month:
        year, month = store.latest.year, store.latest.month
    ids = [s.item_id for s in b.skus]
    g = T.month_grid(store.rows, ids, year, month)
    tr = {t["item_id"]: t for t in T.trend(store.rows, ids, St.THRESHOLDS["trend_window_days"])}
    for row in g["rows"]:
        s = b.sku(row["item_id"])
        t = tr[row["item_id"]]
        row.update({"short": s.short, "name": s.name, "label": s.label,
                    "trend": {"recent": t["recent"], "before": t["before"], "change": t["change"],
                              "status": St.trend(t)}})
    any_t = next(iter(tr.values()))
    g["trend_window"] = {"recent_from": _d(any_t["recent_from"]), "recent_to": _d(any_t["recent_to"]),
                         "before_from": _d(any_t["before_from"]), "before_to": _d(any_t["before_to"])}
    g["month_name"] = f"{calendar.month_name[month]} {year}"
    g["platform"] = "Blinkit"
    g["revenue_rule"] = "Revenue = MRP GMV minus brand fund, as in your sheet."
    g["other_platforms"] = b.other_platforms
    g["data_through"] = _d(store.latest)
    return g


def _units_in_order(store: Store, through: date | None):
    u = T.units_by_sku(store.rows, end=through)
    return [(s.name, u.get(s.item_id, 0)) for s in store.book.skus]


def plan_view(store: Store, target: int | None = None, case_size: int | None = None,
              through: date | None = None) -> dict:
    b = store.book
    target = int(target or b.target)
    case_size = int(case_size or b.case_size)
    through = min(through or store.latest, store.latest)
    a = P.allocate(_units_in_order(store, through), target, case_size)

    win = St.THRESHOLDS["share_window_days"]
    r0 = store.latest - timedelta(days=win - 1)
    recent = T.units_by_sku(store.rows, r0, store.latest)
    recent_total = sum(recent.values())

    sheet_units = b.sales_tab.groupby("sku")["units"].sum().to_dict()
    sheet = P.allocate([(n, int(sheet_units.get(n, 0))) for n in b.plan_order], b.target, b.case_size)
    sheet_by = {r["name"]: r for r in sheet["rows"]}

    for r in a["rows"]:
        s = b.sku_by_name(r["name"])
        rs = (recent.get(s.item_id, 0) / recent_total) if recent_total else None
        r.update({"label": s.label, "short": s.short, "item_id": s.item_id,
                  "recent_units": recent.get(s.item_id, 0), "recent_share": rs,
                  "call": St.production_call(r["share"], rs),
                  "sheet_packets": sheet_by[r["name"]]["packets"],
                  "change_vs_sheet": r["packets"] - sheet_by[r["name"]]["packets"]})

    packets = [{"key": b.sku_by_name(r["name"]).key, "jan": r["jan"], "feb": r["feb"]} for r in a["rows"]]
    ing = P.ingredients(packets, b.by_sku)
    y = 1 - b.loss
    for line in ing["lines"]:
        is_base = line["material"] in ("Prawn cracker base", "Popped chip base", "Makhana")
        line["with_loss"] = line["total"] / y if is_base else line["total"]
        line["loss_applies"] = is_base
    pk = P.packaging([(r["name"], r["packets"]) for r in a["rows"]], b.pi_kg, b.pi_yield)
    for row in pk["rows"]:
        row["label"] = b.sku_by_name(row["name"]).label
        row["status"] = St.pouches(row)

    a.update({
        "through": _d(through), "data_from": _d(store.first), "data_through": _d(store.latest),
        "recent_window": {"from": _d(r0), "to": _d(store.latest), "days": win},
        "ingredients": ing, "packaging": pk, "loss": b.loss,
        "sheet": {"target": b.target, "case_size": b.case_size, "through": _d(max(b.sales_tab["date"])),
                  "packets": sheet["packets"]},
        "same_as_sheet": all(r["change_vs_sheet"] == 0 for r in a["rows"]) and target == b.target,
    })
    return a


STOCK_KEYS = {"seasoning": "seasoning", "chip_rolls": "chip_roll", "makhana_rolls": "makhana_roll"}


def _stock_with(book_stock: dict, overrides: dict | None) -> dict:
    if not overrides:
        return book_stock
    st = {k: ([dict(r) for r in v] if isinstance(v, list) else v) for k, v in book_stock.items()}
    for group, kind in STOCK_KEYS.items():
        for r in st[group]:
            k = f"{kind}|{r['label']}"
            if k in overrides and overrides[k] is not None:
                r["stock"] = float(overrides[k])
    for k, field in (("oil", "oil"), ("raw_makhana", "makhana"), ("raw_rice", "rice")):
        if k in overrides and overrides[k] is not None:
            st[field] = float(overrides[k])
    return st


def materials_view(store: Store, mode: str = "plan", packets: dict | None = None,
                   target: int | None = None, through: date | None = None,
                   apply_loss: bool = True, stock: dict | None = None) -> dict:
    """mode 'plan': packets come from the production plan, January and February.
    mode 'custom': packets typed by the user, treated as one run."""
    b = store.book
    flavours = [r["flavour"] for r in b.recipes["chips"]]
    if mode == "plan":
        pv = plan_view(store, target=target, through=through)
        per = {f: {"flavour": f, "jan_chips": 0, "jan_makhana": 0, "feb_chips": 0, "feb_makhana": 0} for f in flavours}
        for r in pv["rows"]:
            fl, product = b.sku_by_name(r["name"]).key
            per[fl][f"jan_{product}"] += r["jan"]
            per[fl][f"feb_{product}"] += r["feb"]
        plan = [per[f] for f in flavours]
        source = {"mode": "plan", "target": pv["target"], "through": pv["through"]}
    else:
        packets = packets or {}
        plan = [{"flavour": f, "jan_chips": float(packets.get(f"{f}|chips", 0) or 0),
                 "jan_makhana": float(packets.get(f"{f}|makhana", 0) or 0),
                 "feb_chips": 0, "feb_makhana": 0} for f in flavours]
        source = {"mode": "custom"}
    single = mode != "plan"

    totals = {}
    for p in plan:
        totals[(p["flavour"], "chips")] = p["jan_chips"] + p["feb_chips"]
        totals[(p["flavour"], "makhana")] = p["jan_makhana"] + p["feb_makhana"]
    calc = M.calculator(totals, b.recipes, b.pack_g, b.loss, apply_loss)
    other = M.calculator(totals, b.recipes, b.pack_g, b.loss, not apply_loss)
    st = _stock_with(b.stock, stock)
    sp = M.stock_and_purchases(plan, b.recipes, st, b.pack_g, b.loss, apply_loss)
    for group in ("seasoning", "chip_rolls", "makhana_rolls", "other"):
        for line in sp[group]:
            line["status"] = St.stock(line, single)
            kind = line.get("kind")
            line["stock_key"] = (kind if kind in ("oil", "raw_makhana", "raw_rice")
                                 else f"{kind}|{line['label']}")
    order = M.what_to_order(sp)
    by_label = {(l.get("kind"), l["label"]): l for g in ("seasoning", "chip_rolls", "makhana_rolls", "other")
                for l in sp[g]}
    for g in order.values():
        for o in g:
            o["status"] = by_label[(o["kind"], o["label"])]["status"]

    for product in ("chips", "makhana"):
        calc[product] = [r for r in calc[product]]
    return {
        "source": source, "single_run": single, "apply_loss": apply_loss, "loss": b.loss,
        "pack_g": b.pack_g, "plan": plan, "calculator": calc,
        "loss_choice": {
            "with_loss": {"raw_rice_chips": (calc if apply_loss else other)["purchase"]["raw_rice_chips"],
                          "makhana": (calc if apply_loss else other)["purchase"]["makhana"]},
            "without_loss": {"raw_rice_chips": (other if apply_loss else calc)["purchase"]["raw_rice_chips"],
                             "makhana": (other if apply_loss else calc)["purchase"]["makhana"]},
        },
        "stock": sp, "order": order,
        "notes": [
            "Recipes, stock and the 147 pouches per kg come from your Raw material calculator workbook.",
            "Rice chips use the potato chip recipes for now, as your sheet says. Confirm with the manufacturer.",
            "No buffer, supplier minimum or stock in transit is included, as in your sheet.",
        ],
    }
