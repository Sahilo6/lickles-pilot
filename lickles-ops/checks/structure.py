"""How the three workbooks are built: a review of their layout, not their numbers.

The formula check (checks/audit.py) asks "is each value right?". This asks
"is the sheet built so values stay right as data arrives?". Every finding is
counted from the workbooks themselves; the advice under each one is a
suggestion for the client, not a change the app makes.

Run:  python -m checks.structure     (prints the review)
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime

from engine import workbooks as W

# Numbers that are not business constants when typed into a formula.
HARMLESS = {"0", "1", "2", "10", "100", "1000"}
RANGE = re.compile(r"(?<![A-Za-z!'\]])\$?([A-Z]{1,3})\$?(\d+):\$?([A-Z]{1,3})(\$?)(\d+)")
DATE_LIT = re.compile(r"DATE\(\s*\d{4}\s*,(\s*\d{1,2}\s*,)?", re.I)   # a typed year, often with a typed month
POSITION = re.compile(r"(?:COLUMN|ROW)\(\)\s*[-+]\s*\d+", re.I)
NUM_LIT = re.compile(r"(?<![\w.$])(\d+\.\d+|\d+)(?![\w.(])")
NUMERIC_TEXT = re.compile(r"-?[\d,]+(\.\d+)?")


def _strip(formula: str) -> str:
    """The formula without quoted text, sheet names, cell references and DATE(...) literals."""
    f = re.sub(r'"[^"]*"', "", formula)
    f = DATE_LIT.sub("", f)
    f = POSITION.sub("", f)
    f = re.sub(r"(?:'[^']+'|[A-Za-z_][\w.]*)!", "", f)
    f = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "", f)
    return f


def _is_data(v) -> bool:
    """A number or a date. Text in a data column is a heading row, not data."""
    return isinstance(v, (int, float, datetime, date)) and not isinstance(v, bool)


def _col(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def _item(id_, practice, colour, found, why, better, examples=None, where=None):
    word = {"red": "Causing errors", "yellow": "Worth changing", "grey": "Minor", "green": "Good"}[colour]
    return {"id": id_, "practice": practice, "colour": colour, "word": word, "found": found,
            "why": why, "better": better, "examples": examples or [], "where": where or []}


def review(audit: dict | None = None, book: W.Book | None = None) -> dict:
    """Read the three workbooks and return the layout findings, worst first."""
    books = {k: (W.open_wb(k, values=False), W.open_wb(k, values=True)) for k in W.TITLES}
    title = W.TITLES

    consts, dates, merged, text_nums, empty_tabs, ext_links = [], [], [], [], [], 0
    fixed_short, fixed_ok, below_grid = [], [], []
    for key, (wf, wv) in books.items():
        for ws in wf.worksheets:
            vs = wv[ws.title]
            if ws.max_row <= 1 and ws.max_column <= 1 and ws["A1"].value in (None, ""):
                empty_tabs.append(f"{title[key]}, tab {ws.title}")
            if ws.merged_cells.ranges:
                merged.append((f"{title[key]}, tab {ws.title}", len(ws.merged_cells.ranges)))
            ranges = defaultdict(list)          # (col, start, end) -> formula cells, same tab, fixed end
            formula_rows = []
            for row in ws.iter_rows():
                for c in row:
                    v = c.value
                    if isinstance(v, str) and v.startswith("="):
                        formula_rows.append(c.row)
                        if "[" in v:
                            ext_links += 1
                        if DATE_LIT.search(v):
                            dates.append((key, ws.title, c.coordinate, v))
                        lits = [n for n in NUM_LIT.findall(_strip(v)) if n not in HARMLESS]
                        if lits:
                            consts.append((key, ws.title, c.coordinate, v, lits))
                        for m in RANGE.finditer(v):
                            if v[:m.start()].endswith("!"):
                                continue                    # another tab's range
                            col1, r1, col2, _, r2 = m.groups()
                            if col1 == col2 and int(r2) - int(r1) >= 20:   # a block of data rows, not a small total
                                ranges[(col1, int(r1), int(r2))].append(c.coordinate)
                    elif isinstance(v, str) and NUMERIC_TEXT.fullmatch(v.strip()) and any(ch.isdigit() for ch in v):
                        text_nums.append((key, ws.title, c.coordinate))
            grid_end = max(formula_rows) if formula_rows else 0
            starts = set()
            by_col = defaultdict(list)
            for (col, r1, r2), cells in ranges.items():
                by_col[col].append((r1, r2, cells))
                if grid_end and r1 > grid_end:
                    starts.add(r1)
            for col, spans in by_col.items():
                covered = set()
                for r1, r2, _ in spans:
                    covered.update(range(r1, r2 + 1))
                first = min(r1 for r1, _, _ in spans)
                missed = [r for r in range(first, vs.max_row + 1)
                          if r not in covered and _is_data(vs.cell(r, _col(col)).value)]
                cells = {c for _, _, cs in spans for c in cs}
                by_start = defaultdict(set)
                for r1, r2, _ in spans:
                    by_start[r1].add(r2)
                drift = {r1: sorted(ends) for r1, ends in by_start.items() if len(ends) > 1}
                rec = (key, ws.title, col, first, max(r2 for _, r2, _ in spans), missed, cells, drift)
                (fixed_short if missed else fixed_ok).append(rec)
            if starts:
                below_grid.append((key, ws.title, min(starts), grid_end))

    items = []

    # 1. Totals read a hand-set block of rows
    def cells_of(recs):
        return len({(k, t, c) for k, t, *_rest, cs, _d in recs for c in cs})
    drifts = [(k, t, col, r1, ends) for k, t, col, _a, _b, _m, _cs, d in fixed_short + fixed_ok for r1, ends in d.items()]
    drift_txt = ""
    if drifts:
        k, t, col, r1, ends = max(drifts, key=lambda d: len(d[4]))
        drift_txt = (f" In {t}, the block that starts at row {r1} ends on {len(ends)} different rows ({ends[0]} to {ends[-1]}), "
                     "because the end row was copied down without a $ in front of it.")
    if fixed_short:
        n = cells_of(fixed_short)
        ex = [f"{title[k]}, tab {t}, column {col}: {len(m)} row{'s' if len(m) > 1 else ''} with data outside every range, first at row {m[0]}"
              for k, t, col, _a, _b, m, _cs, _d in fixed_short[:4]]
        items.append(_item("ranges", "Totals read all the data", "red",
            f"{n:,} formulas add up hand-set blocks of rows, and some rows with data sit outside every block, so they are left out." + drift_txt,
            "Rows pasted outside a range are silently missed. Nothing on the sheet shows it.",
            "Turn the raw rows into an Excel table (Insert, Table) and point the formulas at the table's columns. "
            "A table grows with every paste, so no range has to be stretched by hand.", ex))
    elif fixed_ok:
        n = cells_of(fixed_ok)
        items.append(_item("ranges", "Totals grow with the data", "yellow",
            f"{n:,} formulas add up hand-set blocks of rows. Today every row with data falls inside a block." + drift_txt,
            "The next paste below the last row is left out until every range is stretched by hand, and a range copied down "
            "without $ reads a slightly different block on each row.",
            "Turn the raw rows into an Excel table (Insert, Table) and point the formulas at the table's columns. "
            "A table grows with every paste, so no range has to be stretched by hand.",
            [f"{title[k]}, tab {t}, column {col}: rows {a} to {b}" for k, t, col, a, b, _m, _cs, _d in fixed_ok[:4]]))
    else:
        items.append(_item("ranges", "Totals grow with the data", "green",
            "No formula adds up a hand-set block of data rows.", "", ""))

    # 2. One place for each number
    typed = (audit or {}).get("totals", {}).get("typed_checked", 0)
    typed_bad = typed - (audit or {}).get("totals", {}).get("typed_ok", 0)
    if typed:
        items.append(_item("typed", "Each number is typed once", "red" if typed_bad else "yellow",
            f"{typed:,} cells repeat, by hand, a number that already sits on another tab or workbook"
            + (f". {typed_bad:,} of them no longer match their source." if typed_bad else ". All match their source today.")
            + (" The three workbooks have no links between them." if not ext_links else ""),
            "Every copy has to be retyped when the source changes. One missed copy and two tabs disagree.",
            "Keep each number in one cell and point every other cell at it (='Production'!F7). "
            "Between workbooks, a link or one shared workbook does the same.",
            [i["title"] for i in (audit or {}).get("issues", []) if "typed" in i["title"].lower() or "copy" in i["title"].lower()][:4]))
    else:
        items.append(_item("typed", "Each number is typed once", "green", "No typed copy of another tab's number was found.", "", ""))

    # 3. Dates typed into formulas
    if dates:
        tabs = sorted({f"{title[k]}, tab {s}" for k, s, _, _ in dates})
        items.append(_item("dates", "Dates come from a heading cell", "yellow",
            f"{len(dates):,} formulas have the year, and often the month, typed inside them, as in DATE(2026, 12, ...).",
            "Each new month means editing every one of those formulas by hand. A slip in one edit gives a wrong total that looks right.",
            "Put the date once in the column heading and have the formulas read that cell. A new month is then one changed heading.",
            [f"{title[k]}, {s}!{c}: {f[:70]}" for k, s, c, f in dates[:3]], tabs))

    # 4. Constants typed into formulas
    if consts:
        values = defaultdict(set)
        for k, s, c, f, lits in consts:
            for n in lits:
                values[n].add(f"{s}!{c}")
        top = sorted(values.items(), key=lambda kv: len(kv[1]), reverse=True)
        items.append(_item("constants", "Business numbers live in one settings place", "yellow",
            f"{len(consts):,} formulas have a business number typed inside them: "
            + ", ".join(f"{n} in {len(cells)} formula{'s' if len(cells) > 1 else ''}" for n, cells in top[:5]) + ".",
            "A number hidden inside a formula is easy to miss when it changes, and one tab can end up using an old value.",
            "Make a Settings tab with one labelled cell for each number (moisture loss, pouches a kg, pack weight) "
            "and have formulas read those cells.",
            [f"{title[k]}, {s}!{c}: {f[:70]}" for k, s, c, f, _ in consts[:3]]))
    else:
        items.append(_item("constants", "Business numbers live in one settings place", "green",
            "No business number is typed inside a formula.", "", ""))

    # 5. Raw rows on the same tab as the report
    if below_grid:
        items.append(_item("raw_tab", "Raw data has its own tab", "yellow",
            "; ".join(f"{title[k]}, tab {s}: raw rows start at row {r}, under the report that ends at row {g}"
                      for k, s, r, g in below_grid) + ".",
            "Pasting under a report makes it easy to paste over a formula or into the wrong rows, and the report cannot grow downwards.",
            "Keep the downloaded rows on a tab of their own, exactly as the portal gives them. The report tab only reads from it."))

    # 6. One name per product
    names = defaultdict(lambda: defaultdict(set))      # flavour -> spelling -> workbooks
    for key, (_, wv) in books.items():
        for ws in wv.worksheets:
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    if isinstance(v, str) and len(v) < 80:
                        t = v.lower()
                        for word, flav in W.FLAVOUR_WORDS:
                            if word in t:
                                names[flav][word].add(title[key])
                                break
    varied = {f: s for f, s in names.items() if len(s) > 1}
    ids = {s.item_id for s in (book or W.load()).skus}
    with_codes = set()
    for key, (_, wv) in books.items():
        for ws in wv.worksheets:
            for row in ws.iter_rows(values_only=True):
                if any(isinstance(v, (int, float)) and int(v) == v and int(v) in ids for v in row if v is not None):
                    with_codes.add(title[key])
                    break
    code_note = (f" Only {', '.join(sorted(with_codes))} carries the Blinkit item code; the others match products by name."
                 if 0 < len(with_codes) < len(books) else "")
    if varied or code_note:
        items.append(_item("names", "One name and code per product", "yellow",
            (f"{len(varied)} flavour{'s are' if len(varied) > 1 else ' is'} written in more than one way across the workbooks."
             if varied else "Product names are spelled the same way.") + code_note,
            "Totals that join tabs by name break or double up when a name is spelled differently. "
            "The app had to be taught each spelling to join the three workbooks.",
            "Add a Products tab: one row per SKU with its Blinkit item code, one name, flavour and base. "
            "Every other tab picks the product by code. Where two spellings may be two products, that is your call first (see Needs your answer).",
            [f"{f}: written as " + ", ".join(f"'{w}' ({', '.join(sorted(b))})" for w, b in sorted(s.items())) for f, s in varied.items()][:4]))

    # 7. Numbers stored as text
    if text_nums:
        items.append(_item("text_numbers", "Numbers are stored as numbers", "yellow",
            f"{len(text_nums)} cell{'s hold' if len(text_nums) > 1 else ' holds'} a number typed as text.",
            "A number stored as text is skipped by SUM and breaks comparisons, with no warning.",
            "Retype the cell as a plain number, or use Data, Text to Columns on the column.",
            [f"{title[k]}, {s}!{c}" for k, s, c in text_nums[:4]]))

    # 8. Merged cells
    if merged:
        total = sum(n for _, n in merged)
        items.append(_item("merged", "No merged cells inside tables", "grey",
            f"{total} merged cell ranges: " + ", ".join(f"{w} ({n})" for w, n in sorted(merged, key=lambda x: -x[1])[:4]) + ".",
            "Fine in a title. Inside a table they stop sorting, filtering and copying a column.",
            "Use Format Cells, Alignment, Centre Across Selection for headings instead of merging."))

    # 9. Empty tabs
    if empty_tabs:
        items.append(_item("empty_tabs", "No empty tabs", "grey",
            f"{len(empty_tabs)} empty tab{'s' if len(empty_tabs) > 1 else ''}: {', '.join(empty_tabs)}.",
            "An empty tab makes people wonder what should be there.", "Delete it, or write on it what it is for."))

    order = {"red": 0, "yellow": 1, "grey": 2, "green": 3}
    items.sort(key=lambda i: order[i["colour"]])
    count = {c: sum(i["colour"] == c for i in items) for c in order}
    return {
        "items": items,
        "summary": {"errors": count["red"], "change": count["yellow"], "minor": count["grey"], "good": count["green"]},
        "layout": LAYOUT,
    }


# A proposal for the client, not something the app enforces. It is the shape the app
# already uses inside: each fact held once, every report worked out from it.
LAYOUT = [
    {"tab": "Products", "holds": "One row per SKU: Blinkit item code, name, flavour, base (chips, makhana, prawn), pack grams, case size.",
     "replaces": "Names typed again in each workbook."},
    {"tab": "Settings", "holds": "One labelled cell each: target, moisture loss, pouches a kg, PI yield, pack weight.",
     "replaces": "Numbers typed inside formulas."},
    {"tab": "Blinkit raw", "holds": "Sale lines exactly as downloaded, as an Excel table. Each download is pasted at the bottom.",
     "replaces": "Rows pasted under the tracker grid."},
    {"tab": "Sales by day", "holds": "A pivot of Blinkit raw: SKU by day, units or revenue, any month.",
     "replaces": "One hand-built block of formulas per month."},
    {"tab": "Stock", "holds": "Item, kg in stock, date counted.", "replaces": "Stock typed into the calculator."},
    {"tab": "PI", "holds": "SKU code, kg ordered, pouches.", "replaces": "PI kg typed by hand into the plan."},
    {"tab": "Production and Calculator", "holds": "Formulas only, reading the tabs above by SKU code.",
     "replaces": "Packet counts typed again on several tabs."},
]


if __name__ == "__main__":
    from checks import audit
    r = review(audit.run(write=False))
    print(r["summary"])
    for i in r["items"]:
        print(f"[{i['word']}] {i['practice']}: {i['found']}")
