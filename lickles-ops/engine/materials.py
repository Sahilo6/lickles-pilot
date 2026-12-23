"""Raw material calculator: packets in, kilograms and an order list out.

Rules as written on their Calculator and Stock & purchases tabs:
    packed kg   = packets x pack weight / 1000
    raw base kg = packed kg x base share / (1 - moisture loss)
    oil kg      = packed kg x oil share
    seasoning   = packed kg x spice share
    loss kg     = raw base kg x moisture loss
    Stock is used in January first. February uses what is left.
    The order list rounds each line up to 1 kg.
"""
from __future__ import annotations

import math


def calculator(packets: dict[tuple[str, str], float], recipes: dict[str, list[dict]],
               pack_g: float, loss: float, apply_loss: bool = True) -> dict:
    """packets: {(flavour, 'chips'|'makhana'): count}."""
    y = (1 - loss) if apply_loss else 1.0
    out = {"pack_g": pack_g, "loss": loss, "apply_loss": apply_loss}
    for product in ("chips", "makhana"):
        rows = []
        for rc in recipes[product]:
            n = float(packets.get((rc["flavour"], product), 0) or 0)
            packed = n * pack_g / 1000
            raw = packed * rc["base"] / y
            rows.append({
                "flavour": rc["flavour"], "product": product, "packets": n, "packed_kg": packed,
                "raw_base_kg": raw, "oil_kg": packed * rc["oil"], "seasoning_kg": packed * rc["spice"],
                "loss_kg": raw * loss if apply_loss else 0.0,
                "base_pct": rc["base"], "oil_pct": rc["oil"], "spice_pct": rc["spice"],
                "mix_pct": rc["base"] + rc["oil"] + rc["spice"],
            })
        out[product] = rows
        out[f"{product}_total"] = _sum(rows)
    out["total"] = {k: out["chips_total"][k] + out["makhana_total"][k] for k in out["chips_total"]}
    out["purchase"] = {
        "raw_rice_chips": out["chips_total"]["raw_base_kg"],
        "makhana": out["makhana_total"]["raw_base_kg"],
        "oil": out["total"]["oil_kg"], "seasoning": out["total"]["seasoning_kg"],
    }
    seas = []
    for c, m in zip(out["chips"], out["makhana"]):
        seas.append({"flavour": c["flavour"], "chips_kg": c["seasoning_kg"],
                     "makhana_kg": m["seasoning_kg"], "total_kg": c["seasoning_kg"] + m["seasoning_kg"]})
    out["seasoning_by_flavour"] = seas
    return out


def _sum(rows):
    keys = ("packets", "packed_kg", "raw_base_kg", "oil_kg", "seasoning_kg", "loss_kg")
    return {k: sum(r[k] for r in rows) for k in keys}


def _line(label, stock, jan, feb, **extra):
    s = stock or 0.0
    total = jan + feb
    buy_jan = max(0.0, jan - s)
    buy_feb = max(0.0, total - s - buy_jan)
    return {"label": label, "stock": stock, "jan": jan, "feb": feb, "need": total,
            "buy_jan": buy_jan, "buy_feb": buy_feb, "buy": buy_jan + buy_feb,
            "left": max(0.0, s - total), **extra}


def stock_and_purchases(plan: list[dict], recipes: dict[str, list[dict]], stock: dict,
                        pack_g: float, loss: float, apply_loss: bool = True) -> dict:
    """plan: [{flavour, jan_chips, jan_makhana, feb_chips, feb_makhana}] in recipe order."""
    y = (1 - loss) if apply_loss else 1.0
    ppk = stock["pouches_per_kg"]
    by_fl = {p["flavour"]: p for p in plan}
    zero = {"jan_chips": 0, "jan_makhana": 0, "feb_chips": 0, "feb_makhana": 0}
    chips = {r["flavour"]: r for r in recipes["chips"]}
    makh = {r["flavour"]: r for r in recipes["makhana"]}
    flavours = [r["flavour"] for r in recipes["chips"]]

    def p(fl):
        return by_fl.get(fl, zero)

    seasoning, chip_rolls, makhana_rolls = [], [], []
    for i, fl in enumerate(flavours):
        q = p(fl)
        srow = stock["seasoning"][i]
        seasoning.append(_line(
            srow["label"], srow["stock"],
            (q["jan_chips"] * chips[fl]["spice"] + q["jan_makhana"] * makh[fl]["spice"]) * pack_g / 1000,
            (q["feb_chips"] * chips[fl]["spice"] + q["feb_makhana"] * makh[fl]["spice"]) * pack_g / 1000,
            flavour=fl, kind="seasoning"))
        crow = stock["chip_rolls"][i]
        chip_rolls.append(_line(crow["label"], crow["stock"], q["jan_chips"] / ppk, q["feb_chips"] / ppk,
                                flavour=fl, kind="chip_roll"))
        mrow = stock["makhana_rolls"][i]
        makhana_rolls.append(_line(mrow["label"], mrow["stock"], q["jan_makhana"] / ppk,
                                   q["feb_makhana"] / ppk, flavour=fl, kind="makhana_roll"))
    for extra in stock["chip_rolls"][len(flavours):]:      # Lemon Pepper: stock only, no plan
        chip_rolls.append(_line(extra["label"], extra["stock"], 0.0, 0.0, flavour=None, kind="chip_roll"))

    def tot(month, product, part, divide=1.0):
        rec = chips if product == "chips" else makh
        return sum(p(fl)[f"{month}_{product}"] * rec[fl][part] for fl in flavours) * pack_g / 1000 / divide

    other = [
        _line("Oil", stock["oil"], tot("jan", "chips", "oil") + tot("jan", "makhana", "oil"),
              tot("feb", "chips", "oil") + tot("feb", "makhana", "oil"), kind="oil"),
        _line("Raw makhana", stock["makhana"], tot("jan", "makhana", "base", y),
              tot("feb", "makhana", "base", y), kind="raw_makhana"),
        _line("Rice chips", stock["rice"], tot("jan", "chips", "base", y),
              tot("feb", "chips", "base", y), kind="raw_rice"),
    ]
    fields = ("jan", "feb", "need", "buy_jan", "buy_feb", "buy", "left")

    def summ(label, rows):
        d = {"label": label, "stock": sum((r["stock"] or 0.0) for r in rows)}
        d.update({f: sum(r[f] for r in rows) for f in fields})
        return d

    summary = [summ("Seasoning", seasoning), summ("Chip rolls", chip_rolls),
               summ("Makhana rolls", makhana_rolls)]
    all_rolls = {"label": "All rolls", "stock": summary[1]["stock"] + summary[2]["stock"]}
    all_rolls.update({f: summary[1][f] + summary[2][f] for f in fields})
    summary.append(all_rolls)
    total_packs = sum(q[k] for q in plan for k in zero)
    return {"seasoning": seasoning, "chip_rolls": chip_rolls, "makhana_rolls": makhana_rolls,
            "other": other, "summary": summary, "total_packs": total_packs,
            "pouches_per_kg": ppk, "apply_loss": apply_loss}


def order_line(line: dict) -> dict:
    """One row of 'What to order'. A missing stock figure means HOLD, as on the sheet."""
    if line["stock"] is None:
        return {"label": line["label"], "kind": line.get("kind"), "flavour": line.get("flavour"),
                "hold": True, "need": line["need"], "stock": None,
                "order": None, "jan": None, "feb": None, "short": None, "left": None}
    short = max(0.0, line["need"] - line["stock"])
    order = math.ceil(round(short, 9))
    jan = math.ceil(round(line["buy_jan"], 9))
    return {"label": line["label"], "kind": line.get("kind"), "flavour": line.get("flavour"),
            "hold": False, "need": line["need"], "stock": line["stock"], "short": short,
            "order": order, "jan": jan, "feb": order - jan, "left": line["stock"] + order - line["need"]}


def what_to_order(sp: dict, active_only: bool = True) -> dict:
    """Order list. With active_only, lines with no need are left out, as their
    sheet lists only the flavours in the plan."""
    def pick(rows):
        return [order_line(r) for r in rows if not active_only or r["need"] > 0]

    return {
        "seasoning": pick(sp["seasoning"]),
        "raw": [order_line(r) for r in sp["other"]],
        "chip_rolls": pick(sp["chip_rolls"]),
        "makhana_rolls": pick(sp["makhana_rolls"]),
    }
