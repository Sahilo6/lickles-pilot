"""Corrected copies of the client's three workbooks, and a list of every change.

Only plain errors are corrected: the findings the formula check tags as fixable.
Anything that needs the client's decision is left as it is and listed (moisture
loss, prawn base, sales share date, stock figures).

What is corrected, wherever the check finds it:
  - Tracker, Blinkit tab: any month block with formulas under the wrong heading, ranges
    that end on different rows, or cells that differ from the raw rows. Every cell of the
    block gets the units or revenue formula for its own heading, ranges to row 5000.
  - Production plan: the packet counts typed again on By SKU, PI YEILD, SKU breakdown and
    Paired SKUs become links to the Production tab, so a new target flows through.
    The Paired SKUs total (E5), stored as text, becomes a sum.
  - Raw material calculator: nothing in it is fixable without the client's say, so it is
    copied unchanged.

What is added (not a fix, asked for by the client on 22 Dec, where they typed "Roll?"):
  - Production plan, Production tab: printed rolls from packets. Rolls are '2V', two
    designs side by side at the same kg each, so a pair takes 2 x the bigger design's kg.
    Live formulas, so a new target, sales share or typed packet count flows through.

Each file is edited inside its XML, cell by cell, so everything else in it (the pivot
table, formats, notes, other tabs) stays as it was. Stored results come from a
LibreOffice recalculation of a private copy, so the files show the right numbers even
in a viewer that does not recalculate. The files also ask Excel and Sheets to recalculate
on open. The formula check is then run again on the corrected files.

Run from lickles-ops/:
  .venv/bin/python -m checks.correct                  writes for-client/corrected-sheets/
  LICKLES_DATA=folder .venv/bin/python -m checks.correct --out other-folder --json
The output holds real numbers, so git ignores it.
"""
from __future__ import annotations

import argparse
import calendar
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from dataclasses import dataclass
from xml.sax.saxutils import escape

import openpyxl
from openpyxl.formula.translate import Translator
from openpyxl.utils import column_index_from_string as C
from openpyxl.utils import get_column_letter as L
from openpyxl.utils.cell import coordinate_from_string, range_boundaries

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from checks import audit  # noqa: E402
from engine import workbooks as W  # noqa: E402

DATED = f"{date.today().day} {date.today():%b %Y}"
OUT = HERE.parent / "for-client" / "corrected-sheets"
BOOK_NAMES = {"tracker": "Daily Sales Tracker",
              "plan": "January-February 2027 Production Plan",
              "calc": "Raw material calculator by flavour"}


def file_name(key: str, changed: bool) -> str:
    return f"{BOOK_NAMES[key]} ({'corrected' if changed else 'checked'} {DATED}" + \
        ("" if changed else ", no changes") + ").xlsx"


CHANGES = f"Lickles sheet changes ({DATED}).xlsx"


# --------------------------------------------------------------------------- what to change

@dataclass(frozen=True)
class Put:
    """A cell to write that the plain 'formula text' form cannot say: a typed label
    (kind 't') or a formula, either one taking the style of another cell (like)."""
    text: str
    kind: str = "f"
    like: str | None = None


def formula_text(x) -> str | None:
    if isinstance(x, Put):
        return x.text if x.kind == "f" else None
    return x

def tracker_edits(book: W.Book, res: dict) -> tuple[dict, list[str]]:
    """Every month block the check tagged: each cell gets the formula for its own heading."""
    blocks = {}
    for i in res["issues"]:
        auto = i.get("auto") or {}
        if auto.get("kind") == "tracker_block":
            blocks[auto["start"]] = auto
    edits, whys = {}, []
    for start, blk in sorted(blocks.items()):
        year, month, n = blk["year"], blk["month"], blk["rows"]
        days = calendar.monthrange(year, month)[1]
        fix = audit._fix_steps(book, start, year, month, days, n)
        units, revenue = (f["text"] for f in fix["formulas"])
        for r in range(start, start + n):
            for day in range(1, days + 1):
                for col, text, origin in ((5 + 2 * (day - 1), units, f"E{start}"),
                                          (6 + 2 * (day - 1), revenue, f"F{start}")):
                    ref = f"{L(col)}{r}"
                    edits[ref] = Translator(text, origin=origin).translate_formula(ref)[1:]
        found = [i["title"].split(": ", 1)[-1] for i in res["issues"]
                 if (i.get("auto") or {}).get("start") == start]
        whys.append(f"{calendar.month_name[month]} block, rows {start} to {start + n - 1} (found: "
                    f"{'; '.join(found)}). The same units formula now sits in every Units column and the "
                    "same revenue formula in every Revenue column, ranges to row 5000.")
    return ({"Blinkit": edits} if edits else {}), whys


def plan_edits(book: W.Book, res: dict) -> tuple[dict, list]:
    """Typed packet counts become links to the Production tab; a text total becomes a sum."""
    kinds = {(i.get("auto") or {}).get("kind") for i in res["issues"]}
    if not kinds & {"plan_links", "paired_total"}:
        return {}, []
    v = W.open_wb("plan", values=True)
    f = W.open_wb("plan", values=False)
    prod_row = {book.sku_by_name(n).key: 7 + i for i, n in enumerate(book.plan_order)}
    edits, skipped = {}, []

    def link(sheet, cell, key, col, what):
        target = f"Production!{col}{prod_row[key]}"
        theirs, plan = v[sheet][cell].value, v["Production"][f"{col}{prod_row[key]}"].value
        if isinstance(f[sheet][cell].value, str) and f[sheet][cell].value.startswith("="):
            return
        if not audit.same(W._num(theirs), W._num(plan)):
            skipped.append(f"{sheet}!{cell} ({what}) differs from {target}, so it was left as typed.")
            return
        edits.setdefault(sheet, {})[cell] = target

    for rc in book.by_sku:
        link("By SKU", f"B{rc['row']}", rc["key"], "D", "January packets")
        link("By SKU", f"C{rc['row']}", rc["key"], "E", "February packets")
    for sheet, first in (("PI YEILD", 4), ("SKU breakdown", 5)):
        for r in range(first, first + 8):
            link(sheet, f"B{r}", W.key_of(v[sheet][f"A{r}"].value), "F", "packets")
    ps = "Paired SKUs"
    for r in (2, 3, 4):
        link(ps, f"C{r}", W.key_of(v[ps][f"B{r}"].value), "F", "packets")
        link(ps, f"E{r}", W.key_of(v[ps][f"D{r}"].value), "F", "packets")
    for r in (8, 9):
        link(ps, f"B{r}", W.key_of(v[ps][f"A{r}"].value), "F", "packets")
    if not (isinstance(f[ps]["B10"].value, str) and f[ps]["B10"].value.startswith("=")):
        edits.setdefault(ps, {})["B10"] = "SUM(B8:B9)"
    if isinstance(v[ps]["E5"].value, str):
        edits.setdefault(ps, {})["E5"] = "SUM(C2:C4,E2:E4)"
    return edits, skipped


ROLL_HEADER = "Roll kg for the pair"
ROLL_ROWS = range(7, 15)                 # Production!A7:A14, the eight SKUs
ROLL_NOTES = [
    "Rolls: each roll prints two designs side by side (2V), the same kg of each. A pair is ordered as "
    "2 x the bigger design's kg, rounded up to a whole kg per design. Pouches per kg is your PI YEILD!B2.",
    "Type packets in column M to set a SKU's count yourself; leave it blank to use Total packets (column F). "
    "Type the kg in one roll in H3 to see the number of rolls.",
    "To confirm: both designs on a roll get the same pouches. Wasabi and Puffy Schezwan have no pair code, so "
    "each takes 2 x its own kg (printed beside Truffle and Jalapeno, as on Paired SKUs).",
    "Not taken off: roll stock you already hold (Raw material calculator, Stock & purchases) and the "
    "+/-15% the PI allows.",
]
ROLL_WIDTHS = {7: 12, 8: 10, 9: 20, 10: 22, 11: 9, 12: 14, 13: 22, 14: 15}


def roll_cells() -> dict:
    """The rolls block on the Production tab: labels, two settings and live formulas."""
    big = "ROUNDUP(ROUND(_xlfn.MAXIFS($J$7:$J$14,$H$7:$H$14,H{r}),6),0)"
    own = "ROUNDUP(ROUND(J{r},6),0)"
    c = {
        "E3": Put("Pouches per kg", "t", "C3"), "F3": Put("'PI YEILD'!B2", "f", "B3"),
        "G3": Put("Kg per roll", "t", "C3"),
        "H6": Put("Roll pair", "t", "F6"), "I6": Put(ROLL_HEADER, "t", "F6"),
        "J6": Put("Roll kg for this design", "t", "F6"), "K6": Put("Rolls", "t", "F6"),
        "L6": Put("Packets used", "t", "F6"), "M6": Put("Your packets (optional)", "t", "F6"),
        "N6": Put("Spare pouches", "t", "F6"),
    }
    for r in ROLL_ROWS:
        b, o = big.format(r=r), own.format(r=r)
        c[f"L{r}"] = Put(f"IF(ISBLANK(M{r}),F{r},M{r})", "f", "F7")
        c[f"J{r}"] = Put(f"L{r}/$F$3", "f", "F7")
        c[f"I{r}"] = Put(f'IF(H{r}="",2*{o},IF(COUNTIF($H$7:H{r},H{r})>1,"",2*{b}))', "f", "F7")
        c[f"K{r}"] = Put(f'IF(OR(I{r}="",ISBLANK($H$3)),"",ROUNDUP(ROUND(I{r}/$H$3,6),0))', "f", "F7")
        c[f"N{r}"] = Put(f'IF(H{r}="",{o},{b})*$F$3-L{r}', "f", "F7")
    for col in "IJLN":
        c[f"{col}15"] = Put(f"SUM({col}7:{col}14)", "f", "F15")
    c["K15"] = Put('IF(ISBLANK($H$3),"",SUM(K7:K14))', "f", "F15")
    for i, note in enumerate(ROLL_NOTES):
        c[f"H{17 + i}"] = Put(note, "t", "A17")
    return c


def plan_additions(book: W.Book) -> tuple[dict, list[str], list[str]]:
    """The rolls block, unless it is there already or the cells it needs hold something."""
    v = W.open_wb("plan", values=True)["Production"]
    if v["I6"].value == ROLL_HEADER:
        return {}, [], []
    cells = roll_cells()
    busy = [ref for ref in cells if v[ref].value not in (None, "")
            and not (ref == "I7" and str(v[ref].value).strip().lower() == "roll?")]
    busy += [f"M{r}" for r in ROLL_ROWS if v[f"M{r}"].value not in (None, "")]
    if busy:
        return {}, [], [f"Rolls were not added: Production {', '.join(busy[:6])} already hold something, "
                        "and the rolls block would write over it."]
    whys = ["Production tab, columns H to N: printed rolls from packets. Column I gives the kg of printed roll "
            "for each pair (I7 held 'Roll?' and now holds the answer for P1). Column J is each design's kg, "
            "K the number of rolls once you type the kg in one roll in H3, L the packets used, M lets you type "
            "your own packet count for a SKU, N the spare pouches pairing leaves. F3 links your 147 pouches per kg "
            "from PI YEILD!B2. A new target or sales share flows through.",
            "Two things to confirm: both designs on a 2V roll get the same pouches, and Wasabi and Puffy Schezwan "
            "(no pair code) each take 2 x their own kg because they are printed beside a design outside the plan. "
            "Roll stock already held and the PI's +/-15% are not taken off."]
    return {"Production": cells}, whys, []


# --------------------------------------------------------------------------- XML editing

CELL = re.compile(r'<c r="([A-Z]+\d+)"([^>]*?)(/>|>(.*?)</c>)', re.S)


def _cells(ref: str):
    c1, r1, c2, r2 = range_boundaries(ref)
    return {f"{L(c)}{r}" for c in range(c1, c2 + 1) for r in range(r1, r2 + 1)}


def _attrs_keep(attrs: str) -> str:
    """Keep the style; drop the type (the result is now a number)."""
    m = re.search(r'\ss="\d+"', attrs)
    return m.group(0) if m else ""


def unshare(xml: str, touched: set[str]) -> str:
    """Shared formulas that touch an edited cell are written out in full on every member."""
    masters = {}
    for m in CELL.finditer(xml):
        fm = re.search(r'<f t="shared" ref="([A-Z0-9:]+)" si="(\d+)">(.*?)</f>', m.group(4) or "", re.S)
        if fm:
            masters[fm.group(2)] = (m.group(1), fm.group(1), fm.group(3))
    hit = {si for si, (_, ref, _) in masters.items() if _cells(ref) & touched}
    if not hit:
        return xml

    def fix(m):
        ref, body = m.group(1), m.group(4) or ""
        fm = re.search(r'<f t="shared"(?: ref="[A-Z0-9:]+")? si="(\d+)"(?:/>|>(.*?)</f>)', body, re.S)
        if not fm or fm.group(1) not in hit or ref in touched:
            return m.group(0)
        origin, _, text = masters[fm.group(1)]
        text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
        full = Translator("=" + text, origin=origin).translate_formula(ref)[1:]
        return m.group(0).replace(fm.group(0), f"<f>{escape(full)}</f>")
    return CELL.sub(fix, xml)


def write_cells(xml: str, cells: dict[str, tuple[str | Put | None, float | None]]) -> str:
    """cells: ref -> (formula, Put or None to keep, value or None for none). Inserts missing cells."""
    left = dict(cells)
    styles = {m.group(1): _attrs_keep(m.group(2)) for m in CELL.finditer(xml)}

    def style(ref, formula, have=""):
        like = formula.like if isinstance(formula, Put) else None
        return styles.get(like, have) if like else have

    def body_xml(formula, value, keep=""):
        if isinstance(formula, Put) and formula.kind == "t":
            return ' t="inlineStr"', f'<is><t xml:space="preserve">{escape(formula.text)}</t></is>'
        f = keep if formula is None else f"<f>{escape(formula_text(formula))}</f>"
        return "", f + ("" if value is None else f"<v>{_num(value)}</v>")

    def put(m):
        ref = m.group(1)
        if ref not in left:
            return m.group(0)
        formula, value = left.pop(ref)
        body = m.group(4) or ""
        fm = re.search(r"<f[^>]*/>|<f[^>]*>.*?</f>", body, re.S)
        t, inner = body_xml(formula, value, fm.group(0) if fm else "")
        return f'<c r="{ref}"{style(ref, formula, _attrs_keep(m.group(2)))}{t}>{inner}</c>'
    xml = CELL.sub(put, xml)

    for ref, (formula, value) in sorted(left.items()):  # cells not present in the sheet yet
        col, row = coordinate_from_string(ref)
        t, inner = body_xml(formula if formula is not None else "", value)
        new = f'<c r="{ref}"{style(ref, formula)}{t}>{inner}</c>'
        rm = re.search(rf'<row r="{row}"([^>]*?)(/>|>(.*?)</row>)', xml, re.S)
        if not rm:
            raise SystemExit(f"Row {row} is missing in the sheet; cannot place {ref}.")
        inner = rm.group(3) or ""
        parts = list(CELL.finditer(inner))
        pos = next((p.start() for p in parts if C(coordinate_from_string(p.group(1))[0]) > C(col)), len(inner))
        inner = inner[:pos] + new + inner[pos:]
        xml = xml[:rm.start()] + f'<row r="{row}"{rm.group(1)}>{inner}</row>' + xml[rm.end():]
    return xml


def _num(x) -> str:
    x = float(x)
    return str(int(x)) if x.is_integer() and abs(x) < 1e15 else repr(x)


def sheet_parts(path: Path) -> dict[str, str]:
    z = zipfile.ZipFile(path)
    wb = z.read("xl/workbook.xml").decode()
    rels = z.read("xl/_rels/workbook.xml.rels").decode()
    out = {}
    for name, rid in re.findall(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
        rel = re.search(rf'<Relationship [^>]*Id="{rid}"[^>]*/>', rels).group(0)
        target = re.search(r'Target="([^"]+)"', rel).group(1)
        out[name.replace("&amp;", "&")] = "xl/" + target.lstrip("/").removeprefix("xl/")
    return out


def rewrite(src: Path, dst: Path, parts: dict[str, str]):
    """Copy the zip member by member, replacing only the given parts."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            data = parts[info.filename].encode() if info.filename in parts else zin.read(info.filename)
            zout.writestr(info, data, compress_type=info.compress_type)


def recalc_on_open(wb_xml: str) -> str:
    if "<calcPr/>" in wb_xml:
        return wb_xml.replace("<calcPr/>", '<calcPr fullCalcOnLoad="1"/>')
    if "fullCalcOnLoad" in wb_xml:
        return wb_xml
    return re.sub(r"<calcPr", '<calcPr fullCalcOnLoad="1"', wb_xml, count=1)


def set_widths(xml: str, widths: dict[int, float]) -> str:
    """Column widths: the given columns get their own width, the rest keep theirs."""
    if not widths:
        return xml
    m = re.search(r"<cols>(.*?)</cols>", xml, re.S)
    per: dict[int, str] = {}
    if m:
        for cm in re.finditer(r"<col ([^>]*?)/>", m.group(1)):
            attrs = cm.group(1)
            lo, hi = int(re.search(r'min="(\d+)"', attrs).group(1)), int(re.search(r'max="(\d+)"', attrs).group(1))
            rest = re.sub(r'\s*(min|max)="\d+"', "", attrs).strip()
            for i in range(lo, hi + 1):
                per[i] = rest
    for i, w in widths.items():
        per[i] = f'customWidth="1" width="{w}"'
    out, cols = [], sorted(per)
    i = 0
    while i < len(cols):
        j = i
        while j + 1 < len(cols) and cols[j + 1] == cols[j] + 1 and per[cols[j + 1]] == per[cols[i]]:
            j += 1
        out.append(f'<col min="{cols[i]}" max="{cols[j]}" {per[cols[i]]}/>')
        i = j + 1
    new = "<cols>" + "".join(out) + "</cols>"
    if m:
        return xml[:m.start()] + new + xml[m.end():]
    return xml.replace("<sheetData", new + "<sheetData", 1)


# --------------------------------------------------------------------------- LibreOffice recalculation

def lo_values(path: Path, tmp: Path) -> openpyxl.Workbook:
    """Open a copy in LibreOffice with 'always recalculate', save it, read the results."""
    prof = tmp / "lo-profile"
    (prof / "user").mkdir(parents=True, exist_ok=True)
    (prof / "user" / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
        'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
        '<item oor:path="/org.openoffice.Office.Calc/Formula/Load">'
        '<prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item>\n'
        '</oor:items>\n')
    out = tmp / "lo-out"
    out.mkdir(exist_ok=True)
    src = tmp / f"in-{path.name}"
    shutil.copy(path, src)
    subprocess.run(["soffice", f"-env:UserInstallation={prof.as_uri()}", "--headless",
                    "--convert-to", "xlsx", "--outdir", str(out), str(src)],
                   check=True, capture_output=True, timeout=300)
    return openpyxl.load_workbook(out / src.name, data_only=True)


def formula_cells(path: Path) -> dict[str, set[str]]:
    wb = openpyxl.load_workbook(path, data_only=False)
    return {ws.title: {c.coordinate for row in ws.iter_rows() for c in row
                       if isinstance(c.value, str) and c.value.startswith("=")} for ws in wb.worksheets}


def close(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-6)
    return a == b


# --------------------------------------------------------------------------- one workbook

def correct(key: str, edits: dict[str, dict[str, str | Put]], tmp: Path, work: Path,
            widths: dict[str, dict[int, float]] | None = None) -> list[dict]:
    tmp.mkdir(parents=True, exist_ok=True)
    src = W.DATA / W.FILES[key]
    dst = work / W.FILES[key]
    parts_of = sheet_parts(src)
    z = zipfile.ZipFile(src)
    old_v = openpyxl.load_workbook(src, data_only=True)
    old_f = openpyxl.load_workbook(src, data_only=False)

    # 1. formulas in, shared groups written out, no stored results yet
    parts = {}
    for sheet, cells in edits.items():
        xml = unshare(z.read(parts_of[sheet]).decode(), set(cells))
        parts[parts_of[sheet]] = write_cells(xml, {r: (f, None) for r, f in cells.items()})
    for sheet, w in (widths or {}).items():
        parts[parts_of[sheet]] = set_widths(parts.get(parts_of[sheet]) or z.read(parts_of[sheet]).decode(), w)
    parts["xl/workbook.xml"] = recalc_on_open(z.read("xl/workbook.xml").decode())
    stage = tmp / f"stage-{W.FILES[key]}"
    rewrite(src, stage, parts)

    # 2. LibreOffice works out every formula, on the original and on the staged copy.
    #    A cell takes a new stored result only if the edit changed it: cells where
    #    LibreOffice and the sheet already disagree on the original are left alone.
    lo_old = lo_values(src, tmp / "a")
    lo_new = lo_values(stage, tmp / "b")
    new_f = formula_cells(stage)
    updates: dict[str, dict] = {}
    engine_noise = 0
    for sheet, refs in new_f.items():
        for ref in refs:
            edited = ref in edits.get(sheet, {})
            before = old_v[sheet][ref].value
            after = lo_new[sheet][ref].value
            if not edited:
                if close(lo_old[sheet][ref].value, lo_new[sheet][ref].value):
                    if not close(lo_old[sheet][ref].value, before):
                        engine_noise += 1
                    continue          # the edit did not change this cell
            if edited and after == "" and '""' in (formula_text(edits[sheet][ref]) or ""):
                after = None          # a formula that is meant to show blank, e.g. no roll size yet
            if after is not None and not isinstance(after, (int, float)):
                raise SystemExit(f"{sheet}!{ref} worked out to {after!r}, not a number. Stopping.")
            if edited or not close(before, after):
                updates.setdefault(sheet, {})[ref] = after
    if engine_noise:
        print(f"  {engine_noise} cells where LibreOffice and the sheet already disagree; left as they are",
              file=sys.stderr)

    # 3. final file: the same edits, plus stored results
    parts = {}
    for sheet in set(edits) | set(updates):
        xml = z.read(parts_of[sheet]).decode()
        if sheet in edits:
            xml = unshare(xml, set(edits[sheet]))
        cells = {r: (None, val) for r, val in updates.get(sheet, {}).items()}
        for r, f in edits.get(sheet, {}).items():
            cells[r] = (f, updates.get(sheet, {}).get(r))
        parts[parts_of[sheet]] = set_widths(write_cells(xml, cells), (widths or {}).get(sheet, {}))
    parts["xl/workbook.xml"] = recalc_on_open(z.read("xl/workbook.xml").decode())
    work.mkdir(parents=True, exist_ok=True)
    rewrite(src, dst, parts)

    # 4. the change list
    rows = []
    for sheet in sorted(set(edits) | set(updates)):
        for ref in sorted(set(edits.get(sheet, {})) | set(updates.get(sheet, {})),
                          key=lambda x: (coordinate_from_string(x)[1], C(coordinate_from_string(x)[0]))):
            bf = old_f[sheet][ref].value
            rows.append({"book": key, "sheet": sheet, "cell": ref,
                         "before_formula": bf if isinstance(bf, str) and bf.startswith("=") else
                         ("(empty)" if bf is None else f"(typed: {bf})"),
                         "after_formula": _after_text(edits[sheet][ref]) if ref in edits.get(sheet, {})
                         else "(same formula)",
                         "before": old_v[sheet][ref].value, "after": updates.get(sheet, {}).get(ref)})
    return rows


def _after_text(x) -> str:
    if isinstance(x, Put) and x.kind == "t":
        return f"(label: {x.text})"
    return "=" + formula_text(x)


# --------------------------------------------------------------------------- the change list file

def _decision_text(d: dict) -> str:
    """Both figures, side by side. The app does not pick."""
    parts = [d["title"], d.get("detail", "")]
    for r in d.get("rows") or []:
        if isinstance(r, dict) and {"material", "requirements_tab", "calculator"} <= set(r):
            parts.append(f"{r['material']}: production plan {r['requirements_tab']:,.1f} kg, "
                         f"calculator {r['calculator']:,.1f} kg.")
    if d.get("note"):
        parts.append(d["note"])
    return " ".join(p.strip() for p in parts if p and p.strip())


def change_list(rows: list[dict], whys: list[str], skipped: list, before: dict, after: dict, out: Path,
                added: list[str] | None = None):
    from openpyxl.styles import Alignment, Font
    bold = Font(bold=True)
    count = lambda k: sum(1 for r in rows if r["book"] == k)
    edited = lambda k: sum(1 for r in rows if r["book"] == k and r["after_formula"] != "(same formula)")
    kinds = {(i.get("auto") or {}).get("kind") for i in before["issues"]}
    t, tb = after["totals"], before["totals"]
    differ_before = tb["formula_checked"] - tb["formula_ok"]
    differ_after = t["formula_checked"] - t["formula_ok"]

    changed = []
    if whys:
        changed += [(f"Daily Sales Tracker, Blinkit tab. {w}", None) for w in whys]
        changed.append((f"{edited('tracker'):,} formulas written, {count('tracker'):,} cells changed in all "
                        "(the totals in C and D follow the cells they add).", None))
    else:
        changed.append(("Daily Sales Tracker. No fixable error was found, so nothing was changed.", None))
    if kinds & {"plan_links", "paired_total"}:
        parts = []
        if "plan_links" in kinds:
            parts.append("The packet counts typed again on By SKU, PI YEILD, SKU breakdown and Paired SKUs "
                         "now link to the Production tab, so a new target or sales share flows through to "
                         "ingredients, packaging and pairing. Every number is the same as before.")
        if "paired_total" in kinds:
            parts.append("Paired SKUs E5 held the total as text; it is now a sum of C2:C4 and E2:E4.")
        fixed_plan = sum(1 for r in rows if r["book"] == "plan" and r["sheet"] != "Production"
                         and r["after_formula"] != "(same formula)")
        changed.append((f"January-February 2027 Production Plan. {' '.join(parts)} "
                        f"{fixed_plan:,} cells changed.", None))
    else:
        changed.append(("January-February 2027 Production Plan. No fixable error was found, so nothing was "
                        "changed.", None))
    changed.append(("Raw material calculator. Nothing was changed: what the check found in it needs your "
                    "decision (listed below).", None))

    left = [i for i in after["issues"] if i["level"] in ("error", "warning", "note")]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    lines = [
        ("Lickles sheet changes", bold),
        (f"Made on {DATED} by the Lickles ops app, from the copies of your three workbooks it last checked.", None),
        ("", None),
        ("What was changed", bold),
    ] + changed + ([
        ("", None),
        ("What was added", bold),
    ] + [(f"January-February 2027 Production Plan. {a}", None) for a in added] if added else []) + [
        ("", None),
        ("How it was checked", bold),
        (f"Every formula cell was worked out again from the raw rows and the sheets' own inputs. "
         f"Before: {tb['formula_checked']:,} formula cells checked, {differ_before:,} differ. "
         f"In the corrected files: {t['formula_checked']:,} checked, {differ_after:,} differ.", None),
        ("Only the cells listed on the 'Every cell' tab were changed. Formats, notes, the pivot table and the "
         "other tabs are as they were. The files recalculate when opened in Google Sheets or Excel.", None),
        ("", None),
        ("Not changed: your call", bold),
    ] + [(_decision_text(d), None) for d in after["decisions"]] + [
        (f"{i['title']}. {i['detail']}", None) for i in left
    ] + [(s, None) for s in skipped]
    for i, (text, font) in enumerate(lines, 1):
        c = ws.cell(i, 1, text)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if font:
            c.font = font
    ws.column_dimensions["A"].width = 120

    ws2 = wb.create_sheet("Every cell")
    ws2.append(["Workbook", "Tab", "Cell", "Formula before", "Formula after", "Value before", "Value after"])
    for c in ws2[1]:
        c.font = bold
    for r in rows:
        ws2.append([BOOK_NAMES[r["book"]], r["sheet"], r["cell"], r["before_formula"], r["after_formula"],
                    r["before"], r["after"]])
    for col, w in zip("ABCDEFG", (22, 16, 8, 70, 70, 14, 14)):
        ws2.column_dimensions[col].width = w
    ws2.freeze_panes = "A2"
    wb.save(out / CHANGES)


# --------------------------------------------------------------------------- run

def check_folder(folder: Path) -> dict:
    """The formula check on a folder of workbooks, in a fresh process (the engine caches its files)."""
    env = dict(os.environ, LICKLES_DATA=str(folder))
    code = ("import json, sys; from checks import audit; "
            "json.dump(audit.run(write=False), open(sys.argv[1], 'w'), default=str)")
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "check.json"
        out = subprocess.run([sys.executable, "-W", "ignore", "-c", code, str(dest)], cwd=HERE, env=env,
                             capture_output=True, text=True, timeout=300)
        if out.returncode:
            lines = [x for x in out.stderr.strip().splitlines() if x.strip()]
            raise RuntimeError(lines[-1] if lines else "the check stopped without a message")
        return json.loads(dest.read_text())


def build(out: Path) -> dict:
    """Correct the workbooks in W.DATA into out/. Returns a summary of what was done."""
    if not shutil.which("soffice"):
        raise SystemExit("LibreOffice (soffice) is needed for the recalculation.")
    book = W.load()
    before = audit.run(write=False)
    t_edits, whys = tracker_edits(book, before)
    p_edits, skipped = plan_edits(book, before)
    r_edits, added, r_skipped = plan_additions(book)
    skipped += r_skipped
    for sheet, cells in r_edits.items():
        p_edits.setdefault(sheet, {}).update(cells)
    widths = {"plan": {"Production": ROLL_WIDTHS}} if r_edits else {}
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        work = tmp / "corrected"
        work.mkdir()
        for key, edits in (("tracker", t_edits), ("plan", p_edits)):
            if edits:
                print(f"{BOOK_NAMES[key]}...", file=sys.stderr)
                rows += correct(key, edits, tmp / key, work, widths.get(key))
            else:
                shutil.copy(W.DATA / W.FILES[key], work / W.FILES[key])
        shutil.copy(W.DATA / W.FILES["calc"], work / W.FILES["calc"])

        after = check_folder(work)       # the formula check again, on the corrected files
        files = []
        for key in ("tracker", "plan", "calc"):
            n = sum(1 for r in rows if r["book"] == key)
            name = file_name(key, bool(n))
            shutil.copy(work / W.FILES[key], out / name)
            files.append({"key": key, "name": name, "cells": n})
    change_list(rows, whys, skipped, before, after, out, added)

    tb, ta = before["totals"], after["totals"]
    fixed = [i["title"] for i in before["issues"] if i.get("auto")]
    left_titles = {i["title"] for i in after["issues"]}
    return {
        "date": DATED, "folder": str(out), "files": files, "change_list": CHANGES,
        "cells_changed": len(rows),
        "before": {"checked": tb["formula_checked"], "differ": tb["formula_checked"] - tb["formula_ok"]},
        "after": {"checked": ta["formula_checked"], "differ": ta["formula_checked"] - ta["formula_ok"],
                  "unchecked": ta["unchecked"], "typed_differ": ta["typed_checked"] - ta["typed_ok"]},
        "fixed": [f for f in fixed if f not in left_titles],
        "still_found": [f for f in fixed if f in left_titles],
        "left": [{"level": i["level"], "title": i["title"]} for i in after["issues"]
                 if i["level"] in ("error", "warning")],
        "decisions": [d["title"] for d in after["decisions"]],
        "skipped": skipped, "added": added,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT, help="folder to write the corrected files to")
    ap.add_argument("--json", action="store_true", help="print the summary as JSON on the last line")
    args = ap.parse_args()
    res = build(args.out)
    if args.json:
        print(json.dumps(res, default=str))
        return
    a = res["after"]
    print(f"\nFormula check on the corrected files: {a['checked']} checked, {a['differ']} differ, "
          f"{a['unchecked']} not checked; typed cells that differ: {a['typed_differ']}")
    for i in res["left"]:
        print(f"  [{i['level']}] {i['title']}")
    print(f"\n{res['cells_changed']} cells changed. Written to {res['folder']}/")
    for s in res["skipped"]:
        print("  left as typed:", s)


if __name__ == "__main__":
    main()
