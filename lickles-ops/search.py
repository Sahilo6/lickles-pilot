"""The search bar: a typed prompt becomes one calculation.

Rules read the prompt first. They pick one of four calculations and its inputs,
and the engine works out the answer. No number in an answer is written by a
model. A model layer (see ask_model.py) may pick the calculation for prompts
the rules cannot read; it returns the same kind of call and nothing else.
"""
from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

import views as V
from engine import tracker as T
from engine import workbooks as W
from store import Store

TOOLS = ("sales", "plan", "materials", "order")

EXAMPLES = [
    "raw material for 50,000 tandoori chicken chips",
    "plan 2.5 lakh packets",
    "sales of wasabi chips last 7 days",
    "what do we need to order",
    "aglio olio makhana in december",
    "20k shrimp makhana and 10k wasabi chips",
]

NUM = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|lacs?|l|crores?|cr)?\b", re.I)
MULT = {"k": 1e3, "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "l": 1e5,
        "crore": 1e7, "crores": 1e7, "cr": 1e7}
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})


def inr(n) -> str:
    """Indian digit grouping, as the page shows numbers: 250000 -> 2,50,000."""
    n = int(round(float(n)))
    sign, d = ("-" if n < 0 else ""), str(abs(n))
    if len(d) <= 3:
        return sign + d
    head, tail = d[:-3], d[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return sign + ",".join(parts + [tail])


def numbers(text: str) -> list[tuple[float, int, int]]:
    """(value, start, end) for each number. '1,74,096', '50k', '2.5 lakh'."""
    out = []
    for m in NUM.finditer(text):
        v = float(m.group(1).replace(",", ""))
        unit = (m.group(2) or "").lower()
        if unit:
            v *= MULT[unit]
        out.append((v, m.start(), m.end()))
    return out


def find_skus(text: str, book: W.Book) -> list[dict]:
    """Flavours named in the text, each with the product if one is named near it."""
    t = text.lower()
    hits = []
    seen = set()
    for word, flavour in W.FLAVOUR_WORDS:
        for m in re.finditer(re.escape(word), t):
            if (flavour, m.start()) in seen:
                continue
            seen.add((flavour, m.start()))
            after = t[m.end(): m.end() + 28]
            before = t[max(0, m.start() - 12): m.start()]
            product = None
            pm = re.search(r"\b(makhana|chips?|crackers?|popped)\b", after) or \
                re.search(r"\b(makhana|chips?|crackers?)\b", before)
            if pm:
                product = "makhana" if pm.group(1).startswith("makhana") else "chips"
            hits.append({"flavour": flavour, "product": product, "pos": m.start(), "end": m.end()})
    hits.sort(key=lambda h: h["pos"])
    # drop a second hit for the same flavour at an overlapping spot ("hot n spicy shrimp")
    out = []
    for h in hits:
        if out and out[-1]["flavour"] == h["flavour"] and h["pos"] - out[-1]["pos"] < 20:
            out[-1]["product"] = out[-1]["product"] or h["product"]
            continue
        out.append(h)
    return out


def date_range(text: str, store: Store) -> tuple[date, date, str] | None:
    t = text.lower()
    last = store.latest
    m = re.search(r"last\s+(\d+)\s+days?", t)
    if m:
        n = int(m.group(1))
        return last - timedelta(days=n - 1), last, f"last {n} days of data"
    if "last week" in t or "past week" in t:
        return last - timedelta(days=6), last, "last 7 days of data"
    if "yesterday" in t or "latest day" in t or "today" in t:
        return last, last, f"latest day of data ({last:%d %b})"
    m = re.search(r"(\d{1,2})\s*(?:st|nd|rd|th)?\s+([a-z]{3,9})\s*(?:to|-|until|till)\s*(\d{1,2})\s*(?:st|nd|rd|th)?\s+([a-z]{3,9})", t)
    if m and m.group(2) in MONTHS and m.group(4) in MONTHS:
        y = last.year
        a = date(y, MONTHS[m.group(2)], int(m.group(1)))
        b = date(y, MONTHS[m.group(4)], int(m.group(3)))
        return a, b, f"{a:%d %b} to {b:%d %b}"
    m = re.search(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s+([a-z]{3,9})\b", t)
    if m and m.group(2) in MONTHS:
        d = date(last.year, MONTHS[m.group(2)], int(m.group(1)))
        return d, d, f"{d:%d %b %Y}"
    if "this month" in t:
        return date(last.year, last.month, 1), last, f"{calendar.month_name[last.month]} so far"
    for name, i in MONTHS.items():
        if re.search(rf"\b{name}\b", t):
            y = last.year
            end = date(y, i, calendar.monthrange(y, i)[1])
            return date(y, i, 1), min(end, last), f"{calendar.month_name[i]} {y}"
    return None


def strip_dates(text: str) -> str:
    """Remove day numbers that belong to dates so they are not read as packet counts."""
    t = re.sub(r"last\s+\d+\s+days?", " ", text, flags=re.I)
    return re.sub(r"\b\d{1,2}\s*(?:st|nd|rd|th)?\s+(?:" + "|".join(MONTHS) + r")\b", " ", t, flags=re.I)


def parse(q: str, store: Store) -> dict:
    """The call the rules read from the prompt: {tool, args} or {tool: None, reason}."""
    book = store.book
    t = " " + q.lower().strip() + " "
    skus = find_skus(q, book)
    nums = [n for n in numbers(strip_dates(q)) if n[0] >= 1]
    big = [n for n in nums if n[0] >= 100]
    dr = date_range(q, store)

    wants_sales = bool(re.search(r"\b(sales?|sold|sell|selling|revenue|units|trend|tracker|how many)\b", t))
    wants_order = bool(re.search(r"\b(order|buy|purchase|short|shortage|stock)\b", t))
    wants_plan = bool(re.search(r"\b(plan|target|split|production|produce|allocate|allocation)\b", t))
    wants_mat = bool(re.search(r"\b(raw|materials?|ingredients?|seasoning|oil|base|need|needed|require[sd]?|"
                               r"requirement|recipe|kg|packets? of|calculator)\b", t))

    if big and skus and not wants_sales:
        return _materials_call(q, skus, nums, book)
    if wants_sales or (skus and dr and not big):
        args = {"skus": [{"flavour": s["flavour"], "product": s["product"]} for s in skus]}
        if dr:
            args.update({"start": dr[0].isoformat(), "end": dr[1].isoformat(), "period": dr[2]})
        return {"tool": "sales", "args": args}
    if wants_order and not big:
        return {"tool": "order", "args": {}}
    if wants_mat and not skus and (wants_plan or big):
        args = {"mode": "plan"}
        if big:
            args["target"] = int(big[0][0])
        return {"tool": "materials", "args": args}
    if big and (wants_plan or not skus):
        return {"tool": "plan", "args": {"target": int(big[0][0])}}
    if wants_plan:
        return {"tool": "plan", "args": {}}
    if wants_mat and skus:
        return {"tool": None, "reason": "How many packets? For example: 50,000 " +
                f"{skus[0]['flavour'].lower()} {skus[0]['product'] or 'chips'}."}
    if wants_mat:
        return {"tool": "materials", "args": {"mode": "plan"}}
    if skus:
        return {"tool": "sales", "args": {"skus": [{"flavour": s["flavour"], "product": s["product"]} for s in skus]}}
    return {"tool": None, "reason": "I could not match that to a calculation. Try one of the examples."}


def _materials_call(q, skus, nums, book) -> dict:
    """Pair each SKU with the nearest number in the text."""
    packets, used = {}, set()
    for s in skus:
        best = None
        for i, (v, a, b) in enumerate(nums):
            if i in used or v < 100:
                continue
            dist = min(abs(a - s["end"]), abs(s["pos"] - b))
            if best is None or dist < best[0]:
                best = (dist, i, v)
        if best is None:
            continue
        used.add(best[1])
        products = [s["product"]] if s["product"] else _products_for(s["flavour"], book)
        if len(products) != 1:
            return {"tool": None, "reason": f"{s['flavour']} comes as chips and as makhana. Which one? "
                    f"For example: {best[2]:,.0f} {s['flavour'].lower()} chips."}
        packets[f"{s['flavour']}|{products[0]}"] = packets.get(f"{s['flavour']}|{products[0]}", 0) + best[2]
    if not packets:
        return {"tool": None, "reason": "I found a product but no packet count."}
    return {"tool": "materials", "args": {"mode": "custom", "packets": packets}}


def _products_for(flavour: str, book: W.Book) -> list[str]:
    """Products sold today in this flavour. One answer means no need to ask."""
    sold = sorted({s.product for s in book.skus if s.flavour == flavour})
    return sold or ["chips", "makhana"]


# --------------------------------------------------------------------------- running a call

def run_call(call: dict, store: Store) -> dict:
    """Runs one call with the engine and returns what the page shows."""
    tool, args = call["tool"], call.get("args", {})
    b = store.book
    if tool == "materials":
        if args.get("mode", "custom") == "plan":
            view = V.materials_view(store, mode="plan", target=args.get("target"))
            said = "raw material for the production plan" + (f" at {inr(args['target'])} packets" if args.get("target") else "")
            return {"tool": tool, "tab": "materials", "understood": said, "view": view, "args": args}
        packets = {k: float(v) for k, v in args["packets"].items()}
        view = V.materials_view(store, mode="custom", packets=packets)
        parts = [f"{k.split('|')[0]} {k.split('|')[1]} = {inr(v)} packets" for k, v in packets.items()]
        return {"tool": tool, "tab": "materials", "understood": "raw material for " + ", ".join(parts),
                "view": view, "args": {"mode": "custom", "packets": packets}}
    if tool == "plan":
        target = int(args.get("target") or b.target)
        view = V.plan_view(store, target=target)
        return {"tool": tool, "tab": "plan", "understood": f"production plan for {inr(target)} packets, "
                f"split by sales to {store.latest:%d %b}", "view": view, "args": {"target": target}}
    if tool == "order":
        view = V.materials_view(store, mode="plan")
        return {"tool": tool, "tab": "materials", "understood": "what to order for the January and February plan",
                "view": view, "args": {}}
    if tool == "sales":
        start = date.fromisoformat(args["start"]) if args.get("start") else store.first
        end = date.fromisoformat(args["end"]) if args.get("end") else store.latest
        end = min(end, store.latest)
        want = args.get("skus") or []
        chosen = [s for s in b.skus if not want or any(
            w["flavour"] == s.flavour and (w.get("product") in (None, s.product)) for w in want)]
        df = store.rows[(store.rows["date"] >= start) & (store.rows["date"] <= end)]
        d = T.daily(df)
        rows = []
        for s in chosen:
            x = d[d["item_id"] == s.item_id]
            rows.append({"label": s.label, "name": s.name, "item_id": s.item_id,
                         "units": int(x["units"].sum()), "revenue": float(x["revenue"].sum()),
                         "days_with_sales": int((x["units"] > 0).sum())})
        days = (end - start).days + 1
        by_day = d[d["item_id"].isin([s.item_id for s in chosen])].groupby("date")[["units", "revenue"]].sum()
        series = [{"date": (start + timedelta(days=i)).isoformat(),
                   "units": int(by_day["units"].get(start + timedelta(days=i), 0)),
                   "revenue": float(by_day["revenue"].get(start + timedelta(days=i), 0.0))} for i in range(days)]
        period = args.get("period") or f"{start:%d %b} to {end:%d %b %Y}"
        who = ", ".join(r["label"] for r in rows) if want else "all SKUs"
        return {"tool": tool, "tab": "tracker", "understood": f"Blinkit sales of {who}, {period}",
                "view": {"rows": rows, "series": series, "start": start.isoformat(), "end": end.isoformat(),
                         "days": days, "units": sum(r["units"] for r in rows),
                         "revenue": sum(r["revenue"] for r in rows)},
                "args": {"skus": want, "start": start.isoformat(), "end": end.isoformat()}}
    raise ValueError(f"unknown tool {tool}")


def answer(q: str, store: Store, model=None) -> dict:
    """Rules first. If they cannot read the prompt and a model is set, it picks."""
    q = (q or "").strip()
    if not q:
        return {"ok": False, "question": q, "message": "Type a question.", "examples": EXAMPLES}
    call = parse(q, store)
    via = "rules"
    if call["tool"] is None and model is not None:
        try:
            picked = model(q, store)
        except Exception:
            picked = None
        if picked and picked.get("tool") in TOOLS:
            call, via = picked, "claude"
    if call["tool"] is None:
        return {"ok": False, "question": q, "message": call["reason"], "examples": EXAMPLES, "via": via}
    try:
        res = run_call(call, store)
    except Exception as e:
        return {"ok": False, "question": q, "message": f"That could not be worked out: {e}",
                "examples": EXAMPLES, "via": via}
    res.update({"ok": True, "question": q, "via": via})
    return res
