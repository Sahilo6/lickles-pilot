"""Red, yellow, green.

Every status is a colour and a word, so it reads without colour. The numbers in
THRESHOLDS are proposals until the client confirms them. They are settings, and
the page shows them in its legend.
"""
from __future__ import annotations

THRESHOLDS = {
    "trend_red": -0.20,        # last 7 days against the 7 before: 20% down or worse
    "trend_yellow": -0.05,     # 5% to 20% down
    "trend_window_days": 7,
    "share_red_points": 5.0,   # recent sales share against the plan's share, in points
    "share_yellow_points": 2.0,
    "share_window_days": 14,
    "pi_variation": 0.15,      # the packaging order allows 15% either way
    "cover_red_days": 3,       # Blinkit stock on hand lasts fewer than 3 days at recent sales
    "cover_yellow_days": 7,
    "cover_window_days": 14,   # recent sales = average units a day over the last 14 days
    "po_red_days": 3,          # an open PO expires within 3 days
    "po_yellow_days": 7,
    "surge_multiple": 5,       # air date surge planner: demand on the surge days, as a multiple of normal
    "surge_days": 3,           # days the surge lasts from the air date
    "surge_stock_by_days": 3,  # stock should be at Blinkit this many days before airing
}

LEGEND = [
    {"group": "Stock of materials and rolls", "rules": [
        ["red", "Buy now", "Stock does not cover January."],
        ["yellow", "Buy for February", "Stock covers January but not February."],
        ["green", "Covered", "Stock covers both months."],
        ["grey", "No stock figure", "The sheet has no stock number for this line."]]},
    {"group": "Pouches against the packaging order (PI)", "rules": [
        ["red", "Short", "The PI gives fewer pouches than the plan needs, or the SKU is not in the PI."],
        ["yellow", "Tight", "Covered only if the PI arrives in full. A delivery 15% short would not cover it."],
        ["green", "Covered", "Covered even if the PI arrives 15% short."]]},
    {"group": "Sales trend", "rules": [
        ["red", "Falling", "Last 7 days are 20% or more below the 7 days before."],
        ["yellow", "Slipping", "Last 7 days are 5% to 20% below the 7 days before."],
        ["green", "Steady or rising", "Anything better than 5% down."]]},
    {"group": "Production call", "rules": [
        ["red", "Recheck the plan", "This SKU's share of the last 14 days is more than 5 points away from the share the plan used."],
        ["yellow", "Watch", "More than 2 points away."],
        ["green", "On plan", "Within 2 points."]]},
    {"group": "Blinkit stock on hand (proposed, for the client to confirm)", "rules": [
        ["red", "Runs out soon", "Stock on hand lasts fewer than 3 days at the last 14 days' sales."],
        ["yellow", "Low", "Fewer than 7 days."],
        ["green", "Covered", "7 days or more."],
        ["grey", "No recent sales", "No sales in the last 14 days, so days of cover cannot be worked out."]]},
    {"group": "Open Blinkit POs (proposed, for the client to confirm)", "rules": [
        ["red", "Expires soon", "The PO expires within 3 days."],
        ["yellow", "This week", "Expires within 7 days."],
        ["green", "Time left", "More than 7 days left."]]},
    {"group": "Blinkit stock for the Shark Tank surge (proposed, for the client to confirm)", "rules": [
        ["red", "Runs out on day one", "Stock left by the air date does not cover the first surge day."],
        ["yellow", "Send more", "Covers the first day but not the whole surge."],
        ["green", "Covered", "Covers every surge day."],
        ["grey", "No figure", "No recent sales, or the SKU is not in the Stock on Hand file."]]},
]


def s(colour: str, word: str, why: str = "") -> dict:
    return {"colour": colour, "word": word, "why": why}


def stock(line: dict, single_run: bool = False) -> dict:
    if line["need"] <= 0:
        return s("none", "Not needed", "No packets planned for this line.")
    if line["stock"] is None:
        return s("grey", "No stock figure", "Enter the stock to get an order quantity.")
    if line["stock"] < line["jan"] - 1e-9:
        short = line["jan"] - line["stock"]
        return s("red", "Buy now", f"{short:,.1f} kg short for {'this run' if single_run else 'January'}.")
    if line["stock"] < line["need"] - 1e-9:
        return s("yellow", "Buy for February", f"{line['need'] - line['stock']:,.1f} kg short for February.")
    return s("green", "Covered", f"{line['stock'] - line['need']:,.1f} kg left after both months.")


def pouches(row: dict) -> dict:
    v = THRESHOLDS["pi_variation"]
    if row["units"] <= 0:
        return s("none", "Not needed")
    if row["pi_kg"] <= 0:
        return s("red", "Not in the PI", f"{row['units']:,.0f} pouches needed, none ordered.")
    if row["surplus"] < 0:
        return s("red", "Short", f"{-row['surplus']:,.0f} pouches short.")
    if row["units"] > row["pi_pouches"] * (1 - v):
        return s("yellow", "Tight", f"Covered only if the PI arrives in full. A {v:.0%} short delivery leaves "
                 f"{row['units'] - row['pi_pouches'] * (1 - v):,.0f} pouches missing.")
    return s("green", "Covered", f"{row['surplus']:,.0f} pouches spare.")


def trend(t: dict) -> dict:
    if t["change"] is None:
        if t["recent"] > 0:
            return s("grey", "New", "No sales in the earlier 7 days to compare with.")
        return s("grey", "No sales", "No sales in either week.")
    pct = f"{t['change']:+.0%}"
    why = f"{t['recent']} units in the last 7 days, {t['before']} in the 7 before ({pct})."
    if t["change"] <= THRESHOLDS["trend_red"]:
        return s("red", "Falling", why)
    if t["change"] <= THRESHOLDS["trend_yellow"]:
        return s("yellow", "Slipping", why)
    return s("green", "Steady" if t["change"] < 0.05 else "Rising", why)


def production_call(plan_share: float, recent_share: float | None) -> dict:
    if recent_share is None:
        return s("grey", "No recent sales")
    drift = (recent_share - plan_share) * 100
    why = (f"{recent_share:.1%} of the last {THRESHOLDS['share_window_days']} days, "
           f"{plan_share:.1%} in the plan ({drift:+.1f} points).")
    a = abs(drift)
    if a > THRESHOLDS["share_red_points"]:
        return s("red", "Selling faster than planned" if drift > 0 else "Selling slower than planned", why)
    if a > THRESHOLDS["share_yellow_points"]:
        return s("yellow", "Watch: selling faster" if drift > 0 else "Watch: selling slower", why)
    return s("green", "On plan", why)


def cover(days: float | None) -> dict:
    """Days of Blinkit stock on hand at recent sales."""
    t = THRESHOLDS
    if days is None:
        return s("grey", "No recent sales", f"No sales in the last {t['cover_window_days']} days.")
    if days < t["cover_red_days"]:
        return s("red", "Runs out soon", f"About {days:,.1f} days of stock at recent sales.")
    if days < t["cover_yellow_days"]:
        return s("yellow", "Low", f"About {days:,.1f} days of stock at recent sales.")
    return s("green", "Covered", f"About {days:,.0f} days of stock at recent sales.")


def po_expiry(days_left: int) -> dict:
    """An open PO and the days until it expires."""
    t = THRESHOLDS
    if days_left < 0:
        return s("red", "Expired", f"Expired {-days_left} day{'s' if days_left != -1 else ''} ago and still open.")
    if days_left <= t["po_red_days"]:
        return s("red", "Expires soon", "Expires today." if days_left == 0 else f"Expires in {days_left} day{'s' if days_left != 1 else ''}.")
    if days_left <= t["po_yellow_days"]:
        return s("yellow", "This week", f"Expires in {days_left} days.")
    return s("green", "Time left", f"Expires in {days_left} days.")


def surge_stock(row: dict, surge_days: int) -> dict:
    """Blinkit stock left by the air date against the surge demand."""
    if row["per_day"] <= 0:
        return s("grey", "No recent sales", "No sales in the last 14 days, so the surge cannot be sized.")
    if row["at_air"] is None:
        return s("grey", "No stock figure", "Not in the Stock on Hand file." if row["on_hand"] is None and row.get("stock_loaded")
                 else "Fetch Stock on Hand on Portal fetch to see what to send.")
    if row["at_air"] >= row["surge_demand"] - 1e-9:
        return s("green", "Covered", f"About {row['at_air']:,.0f} packets left by the air date, "
                 f"{row['surge_demand']:,.0f} needed over {surge_days} days.")
    if row["at_air"] >= row["day_one"] - 1e-9:
        return s("yellow", "Send more", f"Lasts about {row['at_air'] / row['day_one']:,.1f} of the {surge_days} surge days. "
                 f"Send {row['send']:,} packets.")
    return s("red", "Runs out on day one", f"About {row['at_air']:,.0f} packets left by the air date, "
             f"{row['day_one']:,.0f} needed on the first day. Send {row['send']:,} packets.")
