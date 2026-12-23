"""Production plan: a packet target split across SKUs by sales share.

The rules are the ones written on their Production tab:
    cases per month = ROUNDUP(target / (2 x case size))
    exact cases     = sales share x cases per month
    full cases      = INT(exact cases)
    leftover cases go one each to the largest fractions, ties to the higher row
    packets         = final cases x case size, same for both months
"""
from __future__ import annotations

import math
from fractions import Fraction


def cases_per_month(target: int, case_size: int, months: int = 2) -> int:
    return math.ceil(Fraction(int(target), months * int(case_size)))


def allocate(units: list[tuple[str, int]], target: int, case_size: int) -> dict:
    """units: (SKU name, units sold) in the sheet's row order."""
    total = sum(u for _, u in units)
    cpm = cases_per_month(target, case_size)
    rows = []
    for name, u in units:
        share = (u / total) if total else 0.0
        exact = share * cpm
        full = math.floor(exact)
        rows.append({"name": name, "units": u, "share": share, "exact_cases": exact,
                     "full_cases": full, "fraction": round(exact - full, 10)})
    extra = cpm - sum(r["full_cases"] for r in rows)
    # RANK(fraction, descending) + COUNTIF(fractions above, same value) - 1
    order = sorted(range(len(rows)), key=lambda i: (-rows[i]["fraction"], i))
    for rank, i in enumerate(order, start=1):
        r = rows[i]
        r["priority"] = rank
        r["final_cases"] = r["full_cases"] + (1 if rank <= extra else 0)
        r["jan"] = r["final_cases"] * case_size
        r["feb"] = r["jan"]
        r["packets"] = r["jan"] + r["feb"]
    return {
        "target": target, "case_size": case_size, "cases_per_month": cpm, "extra_cases": extra,
        "total_units": total, "rows": rows,
        "jan": sum(r["jan"] for r in rows), "feb": sum(r["feb"] for r in rows),
        "packets": sum(r["packets"] for r in rows),
    }


def ingredients(packets: list[dict], recipes: list[dict]) -> dict:
    """The plan's 'By SKU' and 'Requirements' tabs.

    packets: [{key, jan, feb}], recipes: [{key, label, base_group, pack_g, base, oil}].
    Seasoning share is 1 - base - oil, as on the sheet. No moisture loss here:
    this is finished weight, which is how the Requirements tab states it.
    """
    by_key = {p["key"]: p for p in packets}
    rows = []
    for rc in recipes:
        p = by_key.get(rc["key"], {"jan": 0, "feb": 0})
        seas = 1 - rc["base"] - rc["oil"]
        row = {"label": rc["label"], "key": rc["key"], "base_group": rc["base_group"],
               "jan": p["jan"], "feb": p["feb"], "pack_g": rc["pack_g"],
               "base_pct": rc["base"], "oil_pct": rc["oil"], "seasoning_pct": seas}
        for m in ("jan", "feb"):
            row[f"{m}_base"] = p[m] * rc["pack_g"] * rc["base"] / 1000
            row[f"{m}_oil"] = p[m] * rc["pack_g"] * rc["oil"] / 1000
            row[f"{m}_seasoning"] = p[m] * rc["pack_g"] * seas / 1000
        rows.append(row)

    def tot(field, group=None):
        return sum(r[field] for r in rows if group is None or r["base_group"] == group)

    lines = []
    for label, group, part in [
        ("Prawn cracker base", "prawn", "base"), ("Popped chip base", "chips", "base"),
        ("Makhana", "makhana", "base"), ("Oil", None, "oil"), ("Seasoning", None, "seasoning"),
    ]:
        jan, feb = tot(f"jan_{part}", group), tot(f"feb_{part}", group)
        lines.append({"material": label, "jan": jan, "feb": feb, "total": jan + feb})
    finished = {"material": "Finished weight", "jan": sum(x["jan"] for x in lines),
                "feb": sum(x["feb"] for x in lines)}
    finished["total"] = finished["jan"] + finished["feb"]
    return {"rows": rows, "lines": lines, "finished": finished}


def packaging(units: list[tuple[str, float]], pi_kg: dict[str, float], pouches_per_kg: float) -> dict:
    """Pouches the packaging order (PI) gives against pouches the plan needs."""
    rows = []
    for name, need in units:
        kg = pi_kg.get(name, 0.0)
        pouches = kg * pouches_per_kg
        rows.append({"name": name, "units": need, "pi_kg": kg, "pi_pouches": pouches,
                     "surplus": pouches - need, "required_kg": need / pouches_per_kg,
                     "surplus_kg": kg - need / pouches_per_kg})
    return {
        "rows": rows, "pouches_per_kg": pouches_per_kg,
        "units": sum(r["units"] for r in rows), "pi_kg": sum(r["pi_kg"] for r in rows),
        "pi_pouches": sum(r["pi_pouches"] for r in rows),
        "surplus": sum(r["surplus"] for r in rows),
        "surplus_only": sum(r["surplus"] for r in rows if r["surplus"] > 0),
        "shortfall_only": -sum(r["surplus"] for r in rows if r["surplus"] < 0),
    }


def _up(x: float) -> int:
    """ROUNDUP(ROUND(x, 6), 0), as the sheet writes it, so float noise never adds a kg."""
    return math.ceil(round(x, 6))


def roll_pairs(rows: list[tuple[str, str, float]], pouches_per_kg: float,
               kg_per_roll: float | None = None) -> dict:
    """Printed rolls from packets. rows: (SKU name, pair code, packets) in plan order.

    Rolls are '2V': two designs side by side, the same kg of each. So a pair is
    ordered as 2 x the bigger design's kg, rounded up to a whole kg per design.
    A SKU with no pair code is printed beside a design outside the plan, so it
    still takes 2 x its own kg. The pair's kg sits on its first row only.
    """
    kg = [p / pouches_per_kg for _, _, p in rows]
    big: dict[str, float] = {}
    for (_, pair, _), k in zip(rows, kg):
        if pair:
            big[pair] = max(big.get(pair, 0.0), k)
    seen: set[str] = set()
    out = []
    for (name, pair, p), k in zip(rows, kg):
        side = _up(big[pair]) if pair else _up(k)
        if pair and pair in seen:
            pair_kg = None
        else:
            pair_kg = 2 * side
            if pair:
                seen.add(pair)
        rolls = _up(pair_kg / kg_per_roll) if pair_kg is not None and kg_per_roll else None
        out.append({"name": name, "pair": pair, "packets": p, "design_kg": k, "side_kg": side,
                    "pair_kg": pair_kg, "rolls": rolls, "spare": side * pouches_per_kg - p})
    return {
        "rows": out, "pouches_per_kg": pouches_per_kg, "kg_per_roll": kg_per_roll,
        "pair_kg": sum(r["pair_kg"] or 0 for r in out), "design_kg": sum(kg),
        "packets": sum(r["packets"] for r in out), "spare": sum(r["spare"] for r in out),
        "rolls": sum(r["rolls"] or 0 for r in out) if kg_per_roll else None,
    }
