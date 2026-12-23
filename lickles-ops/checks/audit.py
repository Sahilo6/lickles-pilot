"""Formula check of the client's three workbooks.

For every formula cell, the value stored in the sheet is compared with a value
worked out here from the raw rows and the sheet's own inputs. The rule each
tab states is used, not the formula text, so a wrong formula shows up as a
difference. Typed cells that copy a number from another tab are checked too.

Run:  python -m checks.audit        (prints a summary, writes runtime/checks.json)
"""
from __future__ import annotations

import calendar
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from openpyxl.utils import get_column_letter as L

from engine import materials as M
from engine import plan as P
from engine import tracker as T
from engine import workbooks as W

OUT = Path(__file__).resolve().parent.parent / "runtime" / "checks.json"


def same(a, b) -> bool:
    if a in (None, "") and b in (None, ""):      # a cell a formula leaves blank, stored either way
        return True
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) or isinstance(b, str):
        return str(a).strip() == str(b).strip()
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6)


class Sheets:
    """One workbook opened twice: formulas and stored values."""

    def __init__(self, key: str):
        self.key = key
        self.f = W.open_wb(key, values=False)
        self.v = W.open_wb(key, values=True)
        self.cells: list[dict] = []
        self.seen: set[tuple[str, str]] = set()

    def is_formula(self, sheet, cell) -> bool:
        x = self.f[sheet][cell].value
        return isinstance(x, str) and x.startswith("=")

    def value(self, sheet, cell):
        return self.v[sheet][cell].value

    def formula(self, sheet, cell):
        return self.f[sheet][cell].value

    def check(self, sheet, cell, expected, what="", why=""):
        theirs = self.value(sheet, cell)
        ok = same(theirs, expected)
        self.seen.add((sheet, cell))
        self.cells.append({"sheet": sheet, "cell": cell, "formula": self.is_formula(sheet, cell),
                           "theirs": theirs, "ours": expected, "ok": ok, "what": what,
                           "why": "" if ok else why})
        return ok

    def formula_cells(self) -> list[tuple[str, str]]:
        out = []
        for ws in self.f.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and c.value.startswith("="):
                        out.append((ws.title, c.coordinate))
        return out

    def report(self) -> dict:
        per = defaultdict(lambda: {"formula_cells": 0, "formula_checked": 0, "formula_ok": 0,
                                   "typed_checked": 0, "typed_ok": 0, "differences": []})
        for sheet, _ in self.formula_cells():
            per[sheet]["formula_cells"] += 1
        for c in self.cells:
            p = per[c["sheet"]]
            kind = "formula" if c["formula"] else "typed"
            p[f"{kind}_checked"] += 1
            p[f"{kind}_ok"] += c["ok"]
            if not c["ok"]:
                p["differences"].append({k: c[k] for k in ("cell", "formula", "theirs", "ours", "what", "why")})
        unchecked = [f"{s}!{c}" for s, c in self.formula_cells() if (s, c) not in self.seen]
        sheets = [{"name": ws.title, **per[ws.title]} for ws in self.f.worksheets
                  if per[ws.title]["formula_cells"] or per[ws.title]["typed_checked"]]
        return {"key": self.key, "title": W.TITLES[self.key], "sheets": sheets,
                "unchecked_formula_cells": unchecked}


# --------------------------------------------------------------------------- tracker

def _fix_steps(book: W.Book, start: int, year: int, month: int, days: int, n_rows: int = 8) -> dict:
    """The exact repair for a month block: two formulas, pasted down and across.
    The same formulas, written to a copy of the file, were checked against the raw rows."""
    rows = [r for r, d in zip(book.raw["sheet_row"], book.raw["date"]) if d.year == year and d.month == month]
    first = int(min(rows)) if rows else 605
    end = max(5000, (int(max(book.raw["sheet_row"])) // 1000 + 2) * 1000)
    last_row, last_col = start + n_rows - 1, L(6 + 2 * (days - 1))
    rng = lambda col: f"${col}${first}:${col}${end}"
    day = f"DATE({year},{month},INT((COLUMN()-5)/2)+1)"
    crit = f"{rng('E')},$A{start},{rng('B')},{day}"
    units = f"=SUMIFS({rng('R')},{crit})"
    revenue = f"=SUMIFS({rng('U')},{crit})-SUMIFS({rng('S')},{crit})"
    return {
        "formulas": [{"cell": f"E{start}", "what": "units", "text": units},
                     {"cell": f"F{start}", "what": "revenue", "text": revenue}],
        "steps": [
            f"In the Blinkit tab, click E{start} and paste the units formula. Click F{start} and paste the revenue formula.",
            f"Copy E{start}:F{start} and paste it into E{start + 1}:F{last_row}.",
            f"Copy E{start}:F{last_row} and paste it into G{start}:{last_col}{last_row}. Every day then has the right formula under the right heading.",
            f"The totals in C and D add these cells, so they come right on their own. The ranges now end at row {end} for every SKU, so rows pasted later are counted too.",
        ],
        "time": "About two minutes, in Google Sheets or Excel.",
    }


MONTH_WORDS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}


def month_blocks(ws, raw_dates) -> list[tuple[int, int, int, int]]:
    """Every month block in the Blinkit grid: (first SKU row, SKU rows, year, month).

    A block has a header row with Code and Name in A and B, the first day's heading
    ('1st dec') in E of the row above, and one row per SKU with a numeric code in A.
    The year is the one the raw rows give for that month."""
    years: dict[int, Counter] = defaultdict(Counter)
    for d in raw_dates:
        years[d.month][d.year] += 1
    last = max(raw_dates)
    out = []
    for r in range(2, ws.max_row + 1):
        if (str(ws.cell(r, 1).value or "").strip().lower() != "code"
                or str(ws.cell(r, 2).value or "").strip().lower() != "name"):
            continue
        words = re.findall(r"[a-z]+", str(ws.cell(r - 1, 5).value or "").lower())
        month = next((MONTH_WORDS[w[:3]] for w in words if w[:3] in MONTH_WORDS), None)
        if month is None:
            raise ValueError(f"Blinkit tab, E{r - 1}: no month in the heading {ws.cell(r - 1, 5).value!r}.")
        year = (years[month].most_common(1)[0][0] if years[month]
                else last.year + (1 if month < last.month else 0))
        n = 0
        while isinstance(ws.cell(r + 1 + n, 1).value, (int, float)):
            n += 1
        if n:
            out.append((r + 1, n, year, month))
    return out


def audit_tracker(book: W.Book, issues: list) -> dict:
    S = Sheets("tracker")
    sh = "Blinkit"
    ws_f = S.f[sh]
    d = T.daily(book.raw)
    cell = {(int(r.item_id), r.date): (int(r.units), float(r.revenue)) for r in d.itertuples()}
    last = max(book.raw["date"])

    blocks = month_blocks(S.v[sh], book.raw["date"])
    if not blocks:
        raise ValueError("The Blinkit tab has no month block (a row with Code and Name in A and B).")
    for start, n_rows, year, month in blocks:
        days = calendar.monthrange(year, month)[1]
        mname = calendar.month_name[month]
        auto = {"kind": "tracker_block", "start": start, "rows": n_rows, "year": year, "month": month}
        wrong_kind, ends, pasted, formulas, block_diffs = [], defaultdict(set), 0, 0, 0
        n_before = len(S.cells)
        for r in range(start, start + n_rows):
            item = int(S.value(sh, f"A{r}"))
            name = S.value(sh, f"B{r}")
            tot_u = tot_r = 0
            for day in range(1, days + 1):
                u, rev = cell.get((item, date(year, month, day)), (0, 0.0))
                tot_u += u
                tot_r += rev
                for col, exp, kind, sign in ((5 + 2 * (day - 1), u, "Units", "$R$"),
                                             (6 + 2 * (day - 1), rev, "Revenue", "$U$")):
                    ref = f"{L(col)}{r}"
                    if S.value(sh, ref) is None and S.formula(sh, ref) is None:
                        if exp:
                            S.check(sh, ref, exp, f"{name}, {day} {mname[:3]}, {kind.lower()}",
                                    "The cell is empty but the raw rows have sales for this day.")
                        continue
                    why = ""
                    f = S.formula(sh, ref)
                    if S.is_formula(sh, ref):
                        formulas += 1
                        is_units = f.startswith("=SUMIFS($R$")
                        if is_units != (kind == "Units"):
                            wrong_kind.append(ref)
                            why = (f"The column heading says {kind} but the cell holds the "
                                   f"{'units' if is_units else 'revenue'} formula.")
                        for m in re.finditer(r"\$R\$?\d+:\$R\$?(\d+)", f):
                            ends[r].add(int(m.group(1)))
                    else:
                        pasted += 1
                    S.check(sh, ref, exp, f"{name}, {day} {mname[:3]}, {kind.lower()}",
                            why or "Stored value differs from the raw rows.")
            S.check(sh, f"C{r}", tot_u, f"{name}, {mname} total units",
                    "The total adds the cells in the row, so it carries every wrong cell in the row.")
            S.check(sh, f"D{r}", tot_r, f"{name}, {mname} total revenue",
                    "The total adds the cells in the row, so it carries every wrong cell in the row.")
        if wrong_kind:
            cols = sorted({re.match(r"[A-Z]+", c).group(0) for c in wrong_kind},
                          key=lambda c: (len(c), c))
            issues.append({
                "level": "error", "workbook": "tracker", "sheet": sh,
                "title": f"{mname}: units and revenue formulas sit under the wrong headings",
                "detail": (f"{len(wrong_kind)} cells in columns {cols[0]} to {cols[-1]} "
                           f"(rows {start} to {start + n_rows - 1}) hold the units formula under a Revenue "
                           "heading or the revenue formula under a Units heading. The formulas work "
                           "out the day from the column number, so one column shifted moves every "
                           f"cell after it. All eight {mname} totals in C and D are wrong as a result. "
                           "The fix: write the units formula in every Units column and the revenue "
                           "formula in every Revenue column again, with the end of the range fixed "
                           "with $."),
                "cells": wrong_kind, "auto": auto,
                "fix": _fix_steps(book, start, year, month, days, n_rows)})
        end_rows = {r: sorted(v) for r, v in ends.items()}
        distinct = sorted({e for v in end_rows.values() for e in v})
        if len(distinct) > 1:
            issues.append({
                "level": "warning", "workbook": "tracker", "sheet": sh,
                "title": f"{mname}: each SKU row reads a different number of raw rows",
                "detail": ("The formula ranges end on rows " + ", ".join(map(str, distinct)) +
                           ", one per SKU row, because the end of the range was not fixed with $ "
                           "when the formula was copied down. Rows pasted below "
                           f"{distinct[0]} are counted for some SKUs and not for others."),
                "cells": [f"E{r}" for r in end_rows], "auto": auto,
                **({} if wrong_kind else {"fix": _fix_steps(book, start, year, month, days, n_rows)})})
        block_diffs = sum(1 for c in S.cells[n_before:] if not c["ok"])
        if block_diffs and not wrong_kind and len(distinct) <= 1:
            issues.append({
                "level": "error", "workbook": "tracker", "sheet": sh,
                "title": f"{mname}: {block_diffs} " + ("cell differs" if block_diffs == 1 else "cells differ") + " from the raw rows",
                "detail": ("The stored value differs from the sum of the raw sale lines for that SKU and "
                           "day. The fix writes the units and revenue formulas into every cell of the "
                           f"{mname} block again, so each cell adds the raw rows."),
                "cells": [c["cell"] for c in S.cells[n_before:] if not c["ok"]], "auto": auto,
                "fix": _fix_steps(book, start, year, month, days, n_rows)})
        if pasted and formulas:
            issues.append({
                "level": "note", "workbook": "tracker", "sheet": sh,
                "title": f"{mname}: {pasted} grid cells are pasted values, {formulas} are formulas",
                "detail": ("The pasted values match the raw rows today. They will not change if a "
                           "raw row is corrected or added."),
                "cells": []})

    # raw rows themselves
    raw = book.raw
    bad_gmv = raw[(raw["qty_sold"] * raw["item_mrp"] - raw["mrp_gmv"]).abs() > 1e-6]
    dup_cols = [c for c in raw.columns if c != "sheet_row"]
    dups = raw[raw.duplicated(subset=dup_cols, keep=False)]
    issues.append({
        "level": "ok" if bad_gmv.empty else "error", "workbook": "tracker", "sheet": sh,
        "title": f"Raw rows: {len(raw):,} sale lines, {min(raw['date']):%d %b} to {last:%d %b %Y}",
        "detail": (f"Quantity x MRP equals MRP GMV on {len(raw) - len(bad_gmv):,} of {len(raw):,} rows. "
                   f"{len(dups)} rows are exact repeats of another row. "
                   f"{raw['item_id'].nunique()} products, {raw['city'].nunique()} cities."),
        "cells": [f"B{int(r)}" for r in bad_gmv["sheet_row"]][:50]})

    # Big Basket: links to a pasted pivot
    bb = "Big Basket"
    for r in range(4, 10):
        S.check(bb, f"C{r}", S.value(bb, f"G{r + 12}"), f"{S.value(bb, f'B{r}')}, units")
        S.check(bb, f"D{r}", S.value(bb, f"F{r + 12}"), f"{S.value(bb, f'B{r}')}, revenue")
    S.check(bb, "C10", sum(W._num(S.value(bb, f"G{r}")) for r in range(16, 22)), "Total units")
    S.check(bb, "D10", sum(W._num(S.value(bb, f"F{r}")) for r in range(16, 22)), "Total revenue")
    issues.append({
        "level": "note", "workbook": "tracker", "sheet": "Flipkart Mins and Big Basket",
        "title": "Flipkart Minutes and BigBasket totals cannot be checked",
        "detail": ("Flipkart Minutes totals are typed by hand. BigBasket links to a pasted pivot "
                   "with no dates. There are no raw rows to recompute from, so these numbers are "
                   "shown as typed and marked unchecked."),
        "cells": []})
    return S.report()


# --------------------------------------------------------------------------- production plan

ROLL_HEADER = "Roll kg for the pair"      # Production!I6, written by Fix all (checks/correct.py)


def _blank(x) -> bool:
    return x is None or (isinstance(x, str) and not x.strip())


def audit_rolls(S: "Sheets", pr: str):
    """The printed-rolls block Fix all adds to the Production tab, worked out again from
    the sheet's own packets (F, or M where typed), pair codes (H), yield and roll size."""
    if S.value(pr, "I6") != ROLL_HEADER:
        return
    ppk = W._num(S.value("PI YEILD", "B2"))
    S.check(pr, "F3", ppk, "Pouches per kg, from PI YEILD!B2")
    kpr = None if _blank(S.value(pr, "H3")) else W._num(S.value(pr, "H3"))
    rows = []
    for r in range(7, 15):
        m, h = S.value(pr, f"M{r}"), S.value(pr, f"H{r}")
        packets = W._num(S.value(pr, f"F{r}")) if _blank(m) else W._num(m)
        rows.append((str(S.value(pr, f"A{r}")), "" if _blank(h) else str(h).upper(), packets))
    rp = P.roll_pairs(rows, ppk, kpr)
    for r, x in zip(range(7, 15), rp["rows"]):
        n = x["name"]
        S.check(pr, f"L{r}", x["packets"], f"{n}, packets used for rolls")
        S.check(pr, f"J{r}", x["design_kg"], f"{n}, roll kg for this design")
        S.check(pr, f"I{r}", x["pair_kg"], f"{n}, roll kg for the pair (blank on the pair's second row)")
        S.check(pr, f"K{r}", x["rolls"], f"{n}, rolls (blank until the kg per roll is typed)")
        S.check(pr, f"N{r}", x["spare"], f"{n}, spare pouches")
    S.check(pr, "I15", rp["pair_kg"], "Total roll kg")
    S.check(pr, "J15", rp["design_kg"], "Total design kg")
    S.check(pr, "K15", rp["rolls"], "Total rolls")
    S.check(pr, "L15", rp["packets"], "Total packets used for rolls")
    S.check(pr, "N15", rp["spare"], "Total spare pouches")


def audit_plan(book: W.Book, issues: list) -> dict:
    S = Sheets("plan")
    pr = "Production"
    tab = book.sales_tab
    tab_end = max(tab["date"])
    raw_end = max(book.raw["date"])

    # Sales tab against the tracker's raw rows, SKU by SKU and day by day
    name_of = {s.item_id: s.name for s in book.skus}
    raw = book.raw[book.raw["date"] <= tab_end].copy()
    raw["sku"] = raw["item_id"].map(name_of)
    per_day_raw = raw.groupby(["sku", "date"])["qty_sold"].sum().to_dict()
    per_day_tab = tab.groupby(["sku", "date"])["units"].sum().to_dict()
    keys = set(per_day_raw) | set(per_day_tab)
    diff_days = [k for k in keys if not same(per_day_raw.get(k, 0), per_day_tab.get(k, 0))]
    issues.append({
        "level": "ok" if not diff_days else "error", "workbook": "plan", "sheet": "Sales",
        "title": f"Sales tab against the tracker: {len(keys) - len(diff_days)} of {len(keys)} SKU-days match",
        "detail": (f"The Sales tab holds {len(tab)} rows from {min(tab['date']):%d %b} to "
                   f"{tab_end:%d %b %Y}. Each SKU and day was compared with the tracker's raw rows."
                   + ("" if not diff_days else " Differences: " + "; ".join(
                       f"{k[0]} on {k[1]:%d %b}" for k in sorted(diff_days)[:10]))),
        "cells": []})
    if raw_end > tab_end:
        late = book.raw[book.raw["date"] > tab_end]
        issues.append({
            "level": "warning", "workbook": "plan", "sheet": "Sales",
            "title": f"The plan stops at {tab_end:%d %b}; the tracker runs to {raw_end:%d %b}",
            "detail": (f"{int(late['qty_sold'].sum()):,} units sold from "
                       f"{min(late['date']):%d %b} to {raw_end:%d %b} are in the tracker and not in "
                       "the plan's sales share. The Sales tab is a paste, so it does not follow the tracker."),
            "cells": []})

    units = tab.groupby("sku")["units"].sum().to_dict()
    target = int(W._num(S.value(pr, "B3")))
    case = int(W._num(S.value(pr, "D3")))
    a = P.allocate([(n, int(units.get(n, 0))) for n in book.plan_order], target, case)

    S.check(pr, "B4", a["cases_per_month"], "Cases per month")
    for i, r in enumerate(a["rows"]):
        top, low = 7 + i, 19 + i
        S.check(pr, f"B{top}", r["units"], f"{r['name']}, units sold")
        S.check(pr, f"C{top}", r["share"], f"{r['name']}, sales share")
        S.check(pr, f"D{top}", r["jan"], f"{r['name']}, January packets")
        S.check(pr, f"E{top}", r["feb"], f"{r['name']}, February packets")
        S.check(pr, f"F{top}", r["packets"], f"{r['name']}, total packets")
        S.check(pr, f"A{low}", r["name"], "SKU name")
        S.check(pr, f"B{low}", r["exact_cases"], f"{r['name']}, exact cases")
        S.check(pr, f"C{low}", r["full_cases"], f"{r['name']}, full cases")
        S.check(pr, f"D{low}", r["fraction"], f"{r['name']}, fraction")
        S.check(pr, f"E{low}", r["priority"], f"{r['name']}, priority")
        S.check(pr, f"F{low}", r["final_cases"], f"{r['name']}, final cases")
    S.check(pr, "B15", a["total_units"], "Total units sold")
    S.check(pr, "C15", 1.0, "Total share")
    S.check(pr, "D15", a["jan"], "January packets")
    S.check(pr, "E15", a["feb"], "February packets")
    S.check(pr, "F15", a["packets"], "Total packets")
    S.check(pr, "B28", a["extra_cases"], "Extra cases to distribute")
    audit_rolls(S, pr)
    by_name = {r["name"]: r for r in a["rows"]}
    by_key = {book.sku_by_name(n).key: r for n, r in by_name.items()}

    # typed copies of the packet counts
    typed = []

    def typed_check(sheet, cell, expected, what):
        ok = S.check(sheet, cell, expected, what,
                     "Typed number differs from the Production tab.")
        if not S.is_formula(sheet, cell):  # a link to the Production tab is not a typed copy
            typed.append(f"{sheet}!{cell}")
        return ok

    bs = "By SKU"
    packets = []
    for rc in book.by_sku:
        r, plan_row = rc["row"], by_key[rc["key"]]
        typed_check(bs, f"B{r}", plan_row["jan"], f"{rc['label']}, January packets")
        typed_check(bs, f"C{r}", plan_row["feb"], f"{rc['label']}, February packets")
        # ingredients are checked on the packets the tab itself uses
        packets.append({"key": rc["key"], "jan": W._num(S.value(bs, f"B{r}")),
                        "feb": W._num(S.value(bs, f"C{r}"))})
    ing = P.ingredients(packets, book.by_sku)
    for rc, row in zip(book.by_sku, ing["rows"]):
        r = rc["row"]
        S.check(bs, f"G{r}", row["seasoning_pct"], f"{rc['label']}, seasoning share")
        for col, f in zip("HIJKLM", ("jan_base", "jan_oil", "jan_seasoning",
                                     "feb_base", "feb_oil", "feb_seasoning")):
            S.check(bs, f"{col}{r}", row[f], f"{rc['label']}, {f.replace('_', ' ')} kg")

    rq = "Requirements"
    for i, line in enumerate(ing["lines"] + [ing["finished"]]):
        r = 4 + i
        S.check(rq, f"B{r}", line["jan"], f"{line['material']}, January kg")
        S.check(rq, f"C{r}", line["feb"], f"{line['material']}, February kg")
        S.check(rq, f"D{r}", line["total"], f"{line['material']}, total kg")
    for i, row in enumerate(ing["rows"]):
        r = 12 + i
        S.check(rq, f"B{r}", row["jan_seasoning"], f"{row['label']} seasoning, January kg")
        S.check(rq, f"C{r}", row["feb_seasoning"], f"{row['label']} seasoning, February kg")
        S.check(rq, f"D{r}", row["jan_seasoning"] + row["feb_seasoning"], f"{row['label']} seasoning, total kg")

    # packaging, two tabs with the same sums in a different row order
    def pack_tab(sheet, first, cols, yield_cell, total_row, surplus_cell, short_cell):
        y = W._num(S.value(sheet, yield_cell))
        rows = []
        for r in range(first, first + 8):
            key = W.key_of(S.value(sheet, f"A{r}"))
            typed_check(sheet, f"B{r}", by_key[key]["packets"], f"{S.value(sheet, f'A{r}')}, production units")
            u, kg = W._num(S.value(sheet, f"B{r}")), W._num(S.value(sheet, f"C{r}"))
            rows.append((u, kg))
            vals = {"yield": y, "pouches": kg * y, "surplus": kg * y - u,
                    "required_kg": u / y, "surplus_kg": kg - u / y}
            for col, f in cols.items():
                S.check(sheet, f"{col}{r}", vals[f], f"{S.value(sheet, f'A{r}')}, {f.replace('_', ' ')}")
        tot = {"B": sum(u for u, _ in rows), "C": sum(k for _, k in rows)}
        for col, f in cols.items():
            if f == "yield":
                continue
            tot[col] = {"pouches": sum(k * y for _, k in rows),
                        "surplus": sum(k * y - u for u, k in rows),
                        "required_kg": sum(u / y for u, _ in rows),
                        "surplus_kg": sum(k - u / y for u, k in rows)}[f]
        for col, v in tot.items():
            S.check(sheet, f"{col}{total_row}", v, f"Total, column {col}")
        S.check(sheet, surplus_cell, sum(max(0, k * y - u) for u, k in rows), "Surplus pouches")
        S.check(sheet, short_cell, sum(max(0, u - k * y) for u, k in rows), "Shortfall pouches")

    pack_tab("PI YEILD", 4, {"D": "pouches", "E": "surplus"}, "B2", 12, "B14", "B15")
    pack_tab("SKU breakdown", 5, {"D": "yield", "E": "pouches", "F": "surplus", "G": "required_kg",
                                  "H": "surplus_kg"}, "B2", 13, "B15", "B16")

    ps = "Paired SKUs"
    for r in (2, 3, 4):
        typed_check(ps, f"C{r}", by_key[W.key_of(S.value(ps, f"B{r}"))]["packets"], f"{S.value(ps, f'B{r}')}, units")
        typed_check(ps, f"E{r}", by_key[W.key_of(S.value(ps, f"D{r}"))]["packets"], f"{S.value(ps, f'D{r}')}, units")
    for r in (8, 9):
        typed_check(ps, f"B{r}", by_key[W.key_of(S.value(ps, f"A{r}"))]["packets"], f"{S.value(ps, f'A{r}')}, units")
    paired_total = sum(W._num(S.value(ps, f"{c}{r}")) for r in (2, 3, 4) for c in "CE")
    e5 = S.value(ps, "E5")
    if isinstance(e5, str):
        ok = same(W._num(e5), paired_total)
        issues.append({
            "level": "warning", "workbook": "plan", "sheet": ps,
            "title": "Paired SKUs total is text, not a number",
            "detail": (f"E5 holds the text '{e5}'. " + ("The amount is right" if ok else
                       f"The amount should be {paired_total:,.0f}") +
                       ", but a formula that adds this cell will read it as zero."),
            "cells": ["E5"], "auto": {"kind": "paired_total"}})
    elif S.is_formula(ps, "E5"):
        S.check(ps, "E5", paired_total, "Paired SKUs total")
    typed_check(ps, "B10", sum(W._num(S.value(ps, f"B{r}")) for r in (8, 9)), "Required units total")

    if typed:
        issues.append({
            "level": "warning", "workbook": "plan", "sheet": "By SKU, PI YEILD, SKU breakdown, Paired SKUs",
            "title": f"Packet counts are typed again in {len(typed)} cells on four tabs",
            "detail": ("These cells repeat the Production tab's packets as typed numbers. They match "
                       "today. If the target in Production!B3 or the sales share changes, the "
                       "ingredients, packaging and pairing tabs keep the old numbers."),
            "cells": typed, "auto": {"kind": "plan_links"}})
    return S.report()


# --------------------------------------------------------------------------- raw material calculator

WTO_ROWS = {5: 11, 6: 12, 7: 14, 8: 15, 9: 13, 12: 66, 13: 67, 14: 68,
            16: 24, 17: 25, 18: 26, 19: 27, 20: 28, 23: 38, 24: 39, 25: 42}


def audit_calc(book: W.Book, issues: list, plan_packets: dict) -> dict:
    S = Sheets("calc")
    ca, sp, wo = "Calculator", "Stock & purchases", "What to order"
    pack, loss = book.pack_g, book.loss
    S.check(ca, "F3", 1 - loss, "Base yield")

    typed_packets = {(rc["flavour"], product): rc["packets_typed"]
                     for product in ("chips", "makhana") for rc in book.recipes[product]}
    c = M.calculator(typed_packets, book.recipes, pack, loss)
    cols = {"C": "packed_kg", "D": "raw_base_kg", "E": "oil_kg", "F": "seasoning_kg", "G": "loss_kg",
            "K": "mix_pct"}
    for product, total_row in (("chips", 16), ("makhana", 29)):
        for rc, row in zip(book.recipes[product], c[product]):
            for col, f in cols.items():
                S.check(ca, f"{col}{rc['row']}", row[f], f"{rc['label']} {product}, {f.replace('_', ' ')}")
        t = c[f"{product}_total"]
        for col, f in zip("BCDEFG", ("packets", "packed_kg", "raw_base_kg", "oil_kg", "seasoning_kg", "loss_kg")):
            S.check(ca, f"{col}{total_row}", t[f], f"{product.title()} total, {f.replace('_', ' ')}")
    for col, f in zip("BCDEFG", ("packets", "packed_kg", "raw_base_kg", "oil_kg", "seasoning_kg", "loss_kg")):
        S.check(ca, f"{col}30", c["total"][f], f"Combined total, {f.replace('_', ' ')}")
    for cell, f in (("B32", "raw_rice_chips"), ("D32", "makhana"), ("F32", "oil"), ("H32", "seasoning")):
        S.check(ca, cell, c["purchase"][f], f"Purchase total, {f.replace('_', ' ')}")
    for i, s in enumerate(c["seasoning_by_flavour"]):
        r = 34 + i
        S.check(ca, f"B{r}", s["chips_kg"], f"{s['flavour']} seasoning, chips kg")
        S.check(ca, f"C{r}", s["makhana_kg"], f"{s['flavour']} seasoning, makhana kg")
        S.check(ca, f"D{r}", s["total_kg"], f"{s['flavour']} seasoning, total kg")
    off = [f"{rc['label']} {p}" for p in ("chips", "makhana") for rc in book.recipes[p]
           if not same(rc["base"] + rc["oil"] + rc["spice"], 1.0)]
    if off:
        issues.append({"level": "error", "workbook": "calc", "sheet": ca,
                       "title": "Recipe shares do not add to 100%",
                       "detail": ", ".join(off), "cells": []})

    # Stock & purchases
    mode = book.stock["mode"]
    S.check(sp, "H3", pack, "Pack weight")
    used = []
    for p in book.stock["plan_typed"]:
        r, fl = p["row"], p["flavour"]
        if mode == "Plan":
            u = {k: p[k] for k in ("jan_chips", "jan_makhana", "feb_chips", "feb_makhana")}
        else:
            u = {"jan_chips": typed_packets[(fl, "chips")], "jan_makhana": typed_packets[(fl, "makhana")],
                 "feb_chips": 0, "feb_makhana": 0}
        used.append({"flavour": fl, **u})
        for col, k in zip("FGHI", ("jan_chips", "jan_makhana", "feb_chips", "feb_makhana")):
            S.check(sp, f"{col}{r}", u[k], f"{p['label']}, {k.replace('_', ' ')} used")
    for col, k in zip("BCDE", ("jan_chips", "jan_makhana", "feb_chips", "feb_makhana")):
        S.check(sp, f"{col}64", sum(p[k] for p in book.stock["plan_typed"]), f"Packet total, {k.replace('_', ' ')}")
    for col, k in zip("FGHI", ("jan_chips", "jan_makhana", "feb_chips", "feb_makhana")):
        S.check(sp, f"{col}64", sum(u[k] for u in used), f"Packet total used, {k.replace('_', ' ')}")
    res = M.stock_and_purchases(used, book.recipes, book.stock, pack, loss)
    S.check(sp, "F3", res["total_packs"], "Total packs")
    fcols = dict(zip("CDEFGHI", ("jan", "feb", "need", "buy_jan", "buy_feb", "buy", "left")))
    line_at = {}
    for group, first in (("seasoning", 11), ("chip_rolls", 24), ("makhana_rolls", 38), ("other", 66)):
        for i, line in enumerate(res[group]):
            r = first + i
            line_at[r] = line
            for col, f in fcols.items():
                S.check(sp, f"{col}{r}", line[f], f"{line['label']} ({group.replace('_', ' ')}), {f.replace('_', ' ')}")
    for i, s in enumerate(res["summary"]):
        r = 5 + i
        S.check(sp, f"B{r}", s["stock"], f"{s['label']}, stock")
        for col, f in fcols.items():
            S.check(sp, f"{col}{r}", s[f], f"{s['label']}, {f.replace('_', ' ')}")

    # What to order
    order_at = {}
    for wr, sr in WTO_ROWS.items():
        o = M.order_line(line_at[sr])
        order_at[wr] = o
        label = S.value(wo, f"A{wr}")
        if o["hold"]:
            for col in "BCDFGH":
                S.check(wo, f"{col}{wr}", "HOLD", f"{label}: no stock figure entered")
            S.check(wo, f"E{wr}", o["need"], f"{label}, need kg")
            continue
        for col, f in zip("BCDEFGH", ("order", "jan", "feb", "need", "stock", "short", "left")):
            S.check(wo, f"{col}{wr}", o[f], f"{label}, {f} kg")

    def sums(total_row, rows):
        for col, f in zip("BCDEFGH", ("order", "jan", "feb", "need", "stock", "short", "left")):
            S.check(wo, f"{col}{total_row}", sum(order_at[r][f] for r in rows), f"Subtotal row {total_row}, {f}")
        return {f: sum(order_at[r][f] for r in rows) for f in ("order", "jan", "feb", "need", "stock", "short", "left")}

    seas = sums(10, range(5, 10))
    chip = sums(21, range(16, 21))
    makh = sums(26, range(23, 26))
    for col, f in zip("BCDEFGH", ("order", "jan", "feb", "need", "stock", "short", "left")):
        S.check(wo, f"{col}27", chip[f] + makh[f], f"All active roll designs, {f}")

    roll_rows = [16, 17, 18, 19, 20, 23, 24, 25]
    tot = defaultdict(float)
    for r, src in zip(range(30, 38), roll_rows):
        label = S.value(wo, f"A{r}")
        plan_kg = order_at[src]["order"]
        pi_kg = W._num(S.value(wo, f"D{r}"))
        rate = S.value(wo, f"E{r}")
        vals = {"B": max(0, plan_kg - pi_kg), "C": plan_kg, "G": max(0, pi_kg - plan_kg),
                "H": math.ceil(round(max(0, order_at[src]["short"] - pi_kg * 0.85), 9))}
        if isinstance(rate, (int, float)):
            vals["F"] = pi_kg * rate
        for col, v in vals.items():
            S.check(wo, f"{col}{r}", v, f"{label}, column {col}")
            tot[col] += v
        tot["D"] += pi_kg
    for col in "BCDFGH":
        S.check(wo, f"{col}38", tot[col], f"Total rolls, column {col}")
    S.check(wo, "B39", tot["F"] * 1.18, "PI including 18% GST")
    S.check(wo, "D39", tot["F"] * 1.18 * 0.5, "Advance")
    S.check(wo, "B48", res["total_packs"], "Packets")
    S.check(wo, "D48", res["pouches_per_kg"], "Yield pieces per kg")
    S.check(wo, "F48", mode, "Mode")
    unlisted = math.ceil(max(0, round(res["summary"][0]["buy"] - seas["short"]
                                      + res["summary"][3]["buy"] - (chip["short"] + makh["short"]), 6)))
    S.check(wo, "B49", unlisted, "Unlisted shortfall kg")

    # the typed plan against the production plan workbook
    wrong = []
    for p in book.stock["plan_typed"]:
        for product in ("chips", "makhana"):
            exp = plan_packets.get((p["flavour"], product), {"jan": 0, "feb": 0})
            for m, col in (("jan", {"chips": "B", "makhana": "C"}[product]),
                           ("feb", {"chips": "D", "makhana": "E"}[product])):
                if not S.check(sp, f"{col}{p['row']}", exp[m], f"{p['label']} {product}, {m} packets in the plan",
                               "Typed number differs from the production plan workbook."):
                    wrong.append(f"{col}{p['row']}")
    issues.append({
        "level": "warning" if not wrong else "error", "workbook": "calc", "sheet": sp,
        "title": "The plan in Stock & purchases is a typed copy of the production plan",
        "detail": ("B53:E63 repeats the production plan's packets by hand. " +
                   ("It matches today." if not wrong else f"{len(wrong)} cells differ.") +
                   " It will not follow a change in the production plan, which is a separate file."),
        "cells": [f"B{p['row']}" for p in book.stock["plan_typed"]]})
    if book.stock["rice"] is None:
        issues.append({
            "level": "warning", "workbook": "calc", "sheet": sp,
            "title": "Raw rice chip stock is blank, so its order shows HOLD",
            "detail": ("B68 is empty. Until a figure is entered (0 counts), the order list holds "
                       f"the rice chip line. Need for January and February is {line_at[68]['need']:,.1f} kg."),
            "cells": ["B68"]})
    return S.report()


# --------------------------------------------------------------------------- across workbooks

def cross_checks(book: W.Book, issues: list, decisions: list, plan_alloc: dict):
    # recipes: plan 'By SKU' against the calculator
    diffs = []
    for rc in book.by_sku:
        fl, product = rc["key"]
        cr = next((x for x in book.recipes[product] if x["flavour"] == fl), None)
        if cr is None or not (same(cr["base"], rc["base"]) and same(cr["oil"], rc["oil"])):
            diffs.append(rc["label"])
    issues.append({
        "level": "ok" if not diffs else "error", "workbook": "plan and calc", "sheet": "By SKU, Calculator",
        "title": "Recipes agree between the two workbooks" if not diffs else "Recipes differ between the two workbooks",
        "detail": ("Base, oil and seasoning shares for the eight SKUs are the same on the plan's By SKU "
                   "tab and on the Calculator tab." if not diffs else "Different for: " + ", ".join(diffs)),
        "cells": []})

    packets = [{"key": book.sku_by_name(r["name"]).key, "jan": r["jan"], "feb": r["feb"]} for r in plan_alloc["rows"]]
    ing = P.ingredients(packets, book.by_sku)
    no_loss = {x["material"]: x["total"] for x in ing["lines"]}
    y = 1 - book.loss
    chip_base = no_loss["Prawn cracker base"] + no_loss["Popped chip base"]
    decisions.append({
        "id": "moisture_loss",
        "title": f"Is the {book.loss:.0%} moisture loss added to the raw base or not?",
        "detail": (f"The Calculator divides raw base by {y:.2f}. The production plan's Requirements tab "
                   "does not. For January and February together:"),
        "rows": [
            {"material": "Chip and prawn cracker base", "requirements_tab": chip_base,
             "calculator": chip_base / y, "gap": chip_base / y - chip_base},
            {"material": "Makhana", "requirements_tab": no_loss["Makhana"],
             "calculator": no_loss["Makhana"] / y, "gap": no_loss["Makhana"] / y - no_loss["Makhana"]},
        ],
        "note": "Oil and seasoning are the same in both. The app shows both figures until this is decided.",
    })
    decisions.append({
        "id": "prawn_base",
        "title": "Are prawn crackers a rice chip or a separate base?",
        "detail": ("The Calculator counts Hot Shrimp prawn crackers as rice chips. The production plan "
                   f"lists prawn cracker base on its own line ({no_loss['Prawn cracker base']:,.1f} kg). "
                   "This changes what is ordered, not the totals."),
        "rows": [], "note": ""})
    decisions.append({
        "id": "open_notes",
        "title": "Notes already written on the sheets that are still open",
        "detail": ("Is Hot N Spicy seasoning the same as Hot Shrimp? Is Chicken Schezwan the same as "
                   "Schezwan? Do the potato chip recipes hold for rice chips? The Calculator and "
                   "Stock & purchases tabs ask all three."),
        "rows": [], "note": ""})


def run(write: bool = True) -> dict:
    book = W.load()
    issues: list[dict] = []
    decisions: list[dict] = []
    tracker = audit_tracker(book, issues)
    plan = audit_plan(book, issues)
    units = book.sales_tab.groupby("sku")["units"].sum().to_dict()
    alloc = P.allocate([(n, int(units.get(n, 0))) for n in book.plan_order], book.target, book.case_size)
    plan_packets = {book.sku_by_name(r["name"]).key: {"jan": r["jan"], "feb": r["feb"]} for r in alloc["rows"]}
    calc = audit_calc(book, issues, plan_packets)
    cross_checks(book, issues, decisions, alloc)

    books = [tracker, plan, calc]
    tot = Counter()
    for b in books:
        for s in b["sheets"]:
            tot["formula_cells"] += s["formula_cells"]
            tot["formula_checked"] += s["formula_checked"]
            tot["formula_ok"] += s["formula_ok"]
            tot["typed_checked"] += s["typed_checked"]
            tot["typed_ok"] += s["typed_ok"]
        tot["unchecked"] += len(b["unchecked_formula_cells"])
    order = {"error": 0, "warning": 1, "note": 2, "ok": 3}
    issues.sort(key=lambda i: order[i["level"]])
    out = {"generated": datetime.now().isoformat(timespec="seconds"), "totals": dict(tot),
           "workbooks": books, "issues": issues, "decisions": decisions}
    try:
        from checks import structure
        out["structure"] = structure.review(out, book)
    except Exception as e:          # the layout review must never stop the formula check
        out["structure"] = {"error": f"{type(e).__name__}: {e}", "items": [], "summary": {}, "layout": []}
    if write:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(out, indent=1, default=str))
    return out


if __name__ == "__main__":
    res = run()
    t = res["totals"]
    print(f"Formula cells: {t['formula_cells']}, checked {t['formula_checked']}, "
          f"match {t['formula_ok']}, differ {t['formula_checked'] - t['formula_ok']}, "
          f"not checked {t['unchecked']}")
    print(f"Typed cells checked: {t['typed_checked']}, match {t['typed_ok']}")
    for b in res["workbooks"]:
        print(f"\n{b['title']}")
        for s in b["sheets"]:
            print(f"  {s['name']:<20} formulas {s['formula_cells']:>4}  checked {s['formula_checked']:>4}  "
                  f"ok {s['formula_ok']:>4}  typed ok {s['typed_ok']}/{s['typed_checked']}  "
                  f"differences {len(s['differences'])}")
        if b["unchecked_formula_cells"]:
            print("  NOT CHECKED:", ", ".join(b["unchecked_formula_cells"][:40]))
    print()
    for i in res["issues"]:
        print(f"[{i['level'].upper()}] {i['title']}\n    {i['detail']}")
