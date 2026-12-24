"""Air date surge planner: extra packets and Blinkit stock for a Shark Tank episode.

Rules, all in plain arithmetic so each number can be followed by hand:
    units a day      = units sold over the last 14 days / 14            (Blinkit sales in the app)
    surge demand     = units a day x multiple x surge days               (sold during the surge)
    normal demand    = units a day x surge days                          (the plan already covers this)
    extra packets    = surge demand - normal demand, rounded up to whole cases
    stock at airing  = Blinkit stock on hand - units a day x days from the stock file to the air date
    to send          = surge demand - stock at airing, never below 0, rounded up to a whole packet

The multiple and the number of surge days are assumptions to agree with Lickles,
not a forecast. Nothing here knows how big the spike will really be.
"""
from __future__ import annotations

import math
from datetime import date, timedelta


class SurgeError(ValueError):
    """An input the planner cannot use, said in plain words."""


def validate(air: date | None, today: date, multiple: float, surge_days: int) -> None:
    if air is None:
        raise SurgeError("Type the air date.")
    if air < today:
        raise SurgeError("The air date has passed.")
    if not 1 <= multiple <= 50:
        raise SurgeError("The multiple must be between 1 and 50.")
    if not 1 <= surge_days <= 14:
        raise SurgeError("Surge days must be between 1 and 14.")


def _up(x: float) -> int:
    return math.ceil(round(x, 6))


def sku_rows(skus: list[dict], window_days: int, multiple: float, surge_days: int, case_size: int,
             air: date, stock: dict[int, int] | None = None, stock_date: date | None = None) -> list[dict]:
    """skus: [{item_id, label, name, recent_units}] in plan order.
    stock: Blinkit units on hand by item id, counted on stock_date. None when no file is loaded."""
    days_to_air = (air - stock_date).days if stock_date else None
    rows = []
    for s in skus:
        per_day = s["recent_units"] / window_days
        surge = per_day * multiple * surge_days
        normal = per_day * surge_days
        extra_exact = surge - normal
        extra_cases = _up(extra_exact / case_size) if extra_exact > 0 else 0
        row = {**s, "per_day": per_day, "surge_demand": surge, "normal_demand": normal,
               "extra_exact": extra_exact, "extra_cases": extra_cases, "extra_packets": extra_cases * case_size,
               "day_one": per_day * multiple, "on_hand": None, "drawdown": None, "at_air": None, "send": None}
        if stock is not None:
            on_hand = stock.get(s["item_id"])
            row["on_hand"] = on_hand
            if on_hand is not None and days_to_air is not None:
                draw = per_day * max(days_to_air, 0)
                at_air = max(0.0, on_hand - draw)
                row.update({"drawdown": draw, "at_air": at_air, "send": _up(max(0.0, surge - at_air))})
        rows.append(row)
    return rows


def totals(rows: list[dict]) -> dict:
    def tot(k):
        vals = [r[k] for r in rows if r[k] is not None]
        return sum(vals) if vals else None
    return {k: tot(k) for k in ("recent_units", "per_day", "surge_demand", "normal_demand", "extra_cases",
                                "extra_packets", "on_hand", "at_air", "send")}


def dates(air: date, today: date, stock_by_days: int) -> dict:
    by = air - timedelta(days=stock_by_days)
    return {"air": air, "today": today, "days_to_air": (air - today).days,
            "stock_by": by, "days_to_stock_by": (by - today).days}


def month_of(air: date) -> str:
    """Which plan month the extra packets are made in. The plan covers January and February."""
    return "feb" if air.month == 2 else "jan"
