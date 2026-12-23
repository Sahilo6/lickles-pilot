"""Daily sales tracker: Blinkit sale lines to units and revenue per SKU per day.

Their sheet's rule, kept as is:
    units   = sum of qty_sold
    revenue = sum of mrp_gmv minus sum of total_brand_fund
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

import pandas as pd


def daily(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per SKU per day: units, gmv, brand_fund, revenue."""
    g = (raw.groupby(["item_id", "date"], as_index=False)
            .agg(units=("qty_sold", "sum"), gmv=("mrp_gmv", "sum"),
                 brand_fund=("total_brand_fund", "sum")))
    g["revenue"] = g["gmv"] - g["brand_fund"]
    return g


def month_grid(raw: pd.DataFrame, item_ids: list[int], year: int, month: int) -> dict:
    """The SKU by day grid for one month, in the order of item_ids."""
    days = calendar.monthrange(year, month)[1]
    d = daily(raw)
    d = d[d["date"].map(lambda x: x.year == year and x.month == month)]
    cell = {(int(r.item_id), r.date.day): (int(r.units), float(r.revenue)) for r in d.itertuples()}
    rows = []
    for item in item_ids:
        units = [cell.get((item, k), (0, 0.0))[0] for k in range(1, days + 1)]
        revenue = [cell.get((item, k), (0, 0.0))[1] for k in range(1, days + 1)]
        rows.append({"item_id": item, "units": units, "revenue": revenue,
                     "total_units": sum(units), "total_revenue": sum(revenue)})
    in_month = [x for x in raw["date"] if x.year == year and x.month == month]
    return {
        "year": year, "month": month, "days": days, "rows": rows,
        "first_day": min(in_month).day if in_month else None,
        "last_day": max(in_month).day if in_month else None,
        "day_units": [sum(r["units"][k] for r in rows) for k in range(days)],
        "day_revenue": [sum(r["revenue"][k] for r in rows) for k in range(days)],
        "total_units": sum(r["total_units"] for r in rows),
        "total_revenue": sum(r["total_revenue"] for r in rows),
    }


def units_by_sku(raw: pd.DataFrame, start: date | None = None, end: date | None = None) -> dict[int, int]:
    df = raw
    if start is not None:
        df = df[df["date"] >= start]
    if end is not None:
        df = df[df["date"] <= end]
    return {int(k): int(v) for k, v in df.groupby("item_id")["qty_sold"].sum().items()}


def trend(raw: pd.DataFrame, item_ids: list[int], window: int = 7) -> list[dict]:
    """Last `window` days of data against the `window` days before them."""
    last = max(raw["date"])
    a0, a1 = last - timedelta(days=window - 1), last
    b0, b1 = a0 - timedelta(days=window), a0 - timedelta(days=1)
    now = units_by_sku(raw, a0, a1)
    before = units_by_sku(raw, b0, b1)
    out = []
    for item in item_ids:
        n, b = now.get(item, 0), before.get(item, 0)
        change = None if b == 0 else (n - b) / b
        out.append({"item_id": item, "recent": n, "before": b, "change": change,
                    "recent_from": a0, "recent_to": a1, "before_from": b0, "before_to": b1})
    return out


def months(raw: pd.DataFrame) -> list[tuple[int, int]]:
    return sorted({(d.year, d.month) for d in raw["date"]})
