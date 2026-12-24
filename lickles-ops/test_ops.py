"""Checks for the Lickles ops app. Run:  python test_ops.py

Each engine number is worked out a second way (DuckDB SQL, or exact fractions,
or the value stored in the client's own sheet) and the two must agree.
"""
from __future__ import annotations

import math
import random
import sys
import warnings
from datetime import date
from fractions import Fraction

warnings.filterwarnings("ignore")

import duckdb
import pandas as pd

import search as S
import views as V
from checks import audit
from engine import materials as M
from engine import plan as P
from engine import status as St
from engine import tracker as T
from engine import workbooks as W
from store import FileRejected, Store

PASSED = FAILED = 0


def check(name: str, ok: bool, detail: str = ""):
    global PASSED, FAILED
    if ok:
        PASSED += 1
        print(f"  ok    {name}")
    else:
        FAILED += 1
        print(f"  FAIL  {name}  {detail}")


def close(a, b, tol=1e-6):
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=tol)


book = W.load()
raw = book.raw
con = duckdb.connect()
con.register("raw", raw)


def one(sql: str):
    """One value from DuckDB, the second route for a total."""
    return con.sql(sql).fetchall()[0][0]

ids = [s.item_id for s in book.skus]

print("\n1. Tracker: pandas against DuckDB SQL")
d = T.daily(raw)
sql = con.sql("""
    select item_id, date, sum(qty_sold) as units, sum(mrp_gmv) - sum(total_brand_fund) as revenue
    from raw group by item_id, date
""").df()
a = {(int(r.item_id), r.date): (int(r.units), float(r.revenue)) for r in d.itertuples()}
b = {(int(r.item_id), pd.Timestamp(r.date).date()): (int(r.units), float(r.revenue)) for r in sql.itertuples()}
check("same SKU-days in both", set(a) == set(b), f"{len(a)} vs {len(b)}")
check("units and revenue equal on every SKU-day", all(a[k][0] == b[k][0] and close(a[k][1], b[k][1]) for k in a))
check("raw rows: 1,034 lines, 1 Nov to 18 Dec", len(raw) == 1034 and min(raw["date"]) == date(2026, 11, 1)
      and max(raw["date"]) == date(2026, 12, 18))
check("the email column is not kept", "user_email" not in raw.columns)

print("\n2. Tracker against the client's sheet")
wt = W.open_wb("tracker")["Blinkit"]
nov = T.month_grid(raw, [int(wt.cell(r, 1).value) for r in range(4, 12)], 2026, 11)
bad = 0
for i, row in enumerate(nov["rows"]):
    for day in range(30):
        bad += wt.cell(4 + i, 5 + 2 * day).value != row["units"][day]
        bad += not close(wt.cell(4 + i, 6 + 2 * day).value, row["revenue"][day])
check("November grid: all 480 cells equal the sheet", bad == 0, f"{bad} differ")
dec = T.month_grid(raw, ids, 2026, 12)
aglio = next(r for r in dec["rows"] if book.sku(r["item_id"]).short == "Chips Algio olio")
month_sql = one("select sum(qty_sold) from raw where item_id = 10346658 and month(date) = 12")
check("December Aglio Olio chips is 144 units (the sheet shows 1,936)",
      aglio["total_units"] == 144 == int(month_sql) and wt["C18"].value == 1936)

print("\n3. Production plan")
units = book.sales_tab.groupby("sku")["units"].sum().to_dict()
al = P.allocate([(n, int(units[n])) for n in book.plan_order], 210000, 12)
wp = W.open_wb("plan")["Production"]
check("210,000 packets gives 8,750 cases a month", al["cases_per_month"] == 8750 == wp["B4"].value)
check("105,000 packets in January and in February", al["jan"] == 105000 and al["feb"] == 105000)
check("the eight SKU totals equal Production!F7:F14",
      [r["packets"] for r in al["rows"]] == [wp.cell(r, 6).value for r in range(7, 15)])
check("known values: 46,656 / 48,168 / 26,640 / 28,248 / 14,352 / 20,424 / 17,856 / 7,656",
      [r["packets"] for r in al["rows"]] == [46656, 48168, 26640, 28248, 14352, 20424, 17856, 7656])
thru14 = T.units_by_sku(raw, end=date(2026, 12, 14))
check("units to 14 Dec from the raw rows equal the plan's Sales tab",
      [thru14[s.item_id] for s in book.skus] == [int(units[n]) for n in book.plan_order])


def allocate_exact(us, target, case):
    """Second route: largest remainder with exact fractions."""
    total = sum(us)
    cpm = -(-target // (2 * case))
    exact = [Fraction(u, total) * cpm for u in us]
    full = [x.numerator // x.denominator for x in exact]
    order = sorted(range(len(us)), key=lambda i: (-(exact[i] - full[i]), i))
    for i in order[: cpm - sum(full)]:
        full[i] += 1
    return [f * case for f in full]


rng = random.Random(7)
us = [int(units[n]) for n in book.plan_order]
agree = True
for _ in range(400):
    target = rng.randrange(1000, 900000)
    case = rng.choice([6, 10, 12, 24])
    r = P.allocate(list(zip(book.plan_order, us)), target, case)
    agree &= [x["jan"] for x in r["rows"]] == allocate_exact(us, target, case)
    agree &= r["jan"] == r["cases_per_month"] * case and r["jan"] * 2 >= target
check("400 random targets: float split equals the exact-fraction split, and covers the target", agree)

pk = [{"key": book.sku_by_name(r["name"]).key, "jan": r["jan"], "feb": r["feb"]} for r in al["rows"]]
ing = P.ingredients(pk, book.by_sku)
wr = W.open_wb("plan")["Requirements"]
check("materials equal Requirements!B4:D9",
      all(close(wr.cell(4 + i, 4).value, line["total"]) for i, line in enumerate(ing["lines"] + [ing["finished"]])))
check("finished weight equals packets x 20 g", close(ing["finished"]["total"], 210000 * 20 / 1000))

pairs = [wp.cell(r, 8).value or "" for r in range(7, 15)]
roll_in = [(r["name"], pr, r["packets"]) for r, pr in zip(al["rows"], pairs)]
rp = P.roll_pairs(roll_in, book.pi_yield)
check("rolls at 210,000 packets: P1 656 kg, P2 364, Wasabi 386, P3 278, Schezwan 106; 1,790 in all",
      [x["pair_kg"] for x in rp["rows"]] == [656, None, 364, 386, None, 278, None, 106] and rp["pair_kg"] == 1790)
check("no kg per roll, no roll count; at 50 kg a roll, 14 / 8 / 8 / 6 / 3 rolls",
      rp["rolls"] is None and all(x["rolls"] is None for x in rp["rows"])
      and [x["rolls"] for x in P.roll_pairs(roll_in, 147, 50)["rows"]] == [14, None, 8, 8, None, 6, None, 3])
typed = [(n, pr, 60000 if i == 1 else q) for i, (n, pr, q) in enumerate(roll_in)]
rt = P.roll_pairs(typed, 147)
check("60,000 packets typed for one SKU changes only its pair: P1 818 kg",
      [x["pair_kg"] for x in rt["rows"]] == [818, None, 364, 386, None, 278, None, 106])
ok = True
for _ in range(300):
    q = [rng.randrange(0, 90000) for _ in roll_in]
    out = P.roll_pairs([(n, pr, x) for (n, pr, _), x in zip(roll_in, q)], 147)
    for pr in {pr for pr in pairs if pr}:
        idx = [i for i, x in enumerate(pairs) if x == pr]
        side = out["rows"][idx[0]]["pair_kg"] // 2
        need = max(q[i] for i in idx)
        ok &= side * 147 >= need and (side - 1) * 147 < need or (need == 0 and side == 0)
        ok &= all(out["rows"][i]["spare"] == side * 147 - q[i] for i in idx)
check("300 random counts: each pair's kg covers its bigger design with less than 1 kg to spare per side", ok)

print("\n4. Raw material calculator")
c = M.calculator({("Tandoori Chicken", "chips"): 48168}, book.recipes, book.pack_g, book.loss)
row = c["chips"][0]
wc = W.open_wb("calc")["Calculator"]
check("48,168 Tandoori Chicken chips equals Calculator row 5",
      wc["B5"].value == 48168 and all(close(wc[f"{col}5"].value, row[f]) for col, f in
                                      zip("CDEFG", ("packed_kg", "raw_base_kg", "oil_kg", "seasoning_kg", "loss_kg"))))
check("by hand: 963.36 packed, 770.688 base, 144.504 oil, 163.7712 seasoning",
      close(row["packed_kg"], 963.36) and close(row["raw_base_kg"], 963.36 * 0.68 / 0.85)
      and close(row["oil_kg"], 144.504) and close(row["seasoning_kg"], 163.7712))
no_loss = M.calculator({("Tandoori Chicken", "chips"): 48168}, book.recipes, book.pack_g, book.loss, apply_loss=False)
check("without moisture loss the base is 15% lower and nothing else moves",
      close(no_loss["chips"][0]["raw_base_kg"], row["raw_base_kg"] * 0.85)
      and close(no_loss["chips"][0]["oil_kg"], row["oil_kg"]))
check("every recipe adds to 100%", all(close(r["base"] + r["oil"] + r["spice"], 1) for p in book.recipes.values() for r in p))
st = Store()
mv = V.materials_view(st, mode="plan")
tot = mv["calculator"]["total"]
check("plan mode: seasoning and oil need equal the calculator totals",
      close(sum(l["need"] for l in mv["stock"]["seasoning"]), tot["seasoning_kg"])
      and close(mv["stock"]["other"][0]["need"], tot["oil_kg"]))
check("plan mode: packed weight is 210,000 x 20 g", close(tot["packed_kg"], 4200))
order = {(o["kind"], o["label"]): o for g in mv["order"].values() for o in g}
wo = W.open_wb("calc")["What to order"]
check("order list equals What to order (seasoning, oil, makhana, rolls)",
      order[("seasoning", "Tandoori Chicken")]["order"] == wo["B5"].value
      and order[("oil", "Oil")]["order"] == wo["B12"].value
      and order[("raw_makhana", "Raw makhana")]["order"] == wo["B13"].value
      and order[("chip_roll", "Tandoori Chicken")]["order"] == wo["B16"].value)
check("rice chips are on HOLD until a stock figure is entered", order[("raw_rice", "Rice chips")]["hold"])
mv2 = V.materials_view(st, mode="plan", stock={"raw_rice": 0})
o2 = next(o for o in mv2["order"]["raw"] if o["kind"] == "raw_rice")
check("entering rice chip stock 0 gives an order of 2,535 kg", not o2["hold"] and o2["order"] == 2535)

print("\n5. Formula check of the three workbooks")
res = audit.run(write=False)
t = res["totals"]
check("all 1,352 formula cells are checked", t["formula_cells"] == 1352 == t["formula_checked"] and t["unchecked"] == 0)
diffs = [(b["key"], s["name"], x["cell"]) for b in res["workbooks"] for s in b["sheets"] for x in s["differences"]]
check("72 cells differ", len(diffs) == 72, str(len(diffs)))
check("every difference is in the tracker's December block",
      all(k == "tracker" and sh == "Blinkit" and 18 <= int("".join(ch for ch in c if ch.isdigit())) <= 25 for k, sh, c in diffs))
swap = next(i for i in res["issues"] if "wrong headings" in i["title"])
check("56 cells hold the wrong formula for their heading, columns Z to AF", len(swap["cells"]) == 56
      and {"".join(ch for ch in c if ch.isalpha()) for c in swap["cells"]} == {"Z", "AA", "AB", "AC", "AD", "AE", "AF"})
check("typed copies all match today", t["typed_checked"] == t["typed_ok"])
check("three questions are raised for the client", len(res["decisions"]) == 3)
check("the check finds the November and December blocks itself",
      audit.month_blocks(W.open_wb("tracker")["Blinkit"], raw["date"]) == [(4, 8, 2026, 11), (18, 8, 2026, 12)])
fixable = sorted((i["auto"]["kind"], i["title"].split(":")[0]) for i in res["issues"] if i.get("auto"))
check("four findings are tagged fixable: two in December, two in the plan",
      [k for k, _ in fixable] == ["paired_total", "plan_links", "tracker_block", "tracker_block"]
      and all(t == "December" for k, t in fixable if k == "tracker_block"))
check("questions for the client are never tagged fixable",
      not any(i.get("auto") for i in res["issues"] if "Stock & purchases" in i["sheet"] or "stops at" in i["title"]))

print("\n6. The data store and file checks")
st = Store()
check("starts at 14 Dec, where the plan's Sales tab stops", st.latest == date(2026, 12, 14) and len(st.rows) == 907)
check("same plan as the sheet at the start", V.plan_view(st)["same_as_sheet"])
batch = st.add_rows(st.held.copy(), "test", "held.csv")
check("15 to 18 Dec arrive: 127 rows, 496 units", batch["rows_added"] == 127 and batch["units_added"] == 496
      and st.latest == date(2026, 12, 18) and batch["new_days"] == ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"])
again = st.add_rows(st.held.copy(), "test", "held.csv")
check("the same file again adds nothing", again["rows_added"] == 0 and again["rows_skipped"] == 127 and len(st.rows) == 1034)
tv = V.tracker_view(st, 2026, 12)
check("December totals after the fetch equal the SQL totals",
      tv["total_units"] == one("select sum(qty_sold) from raw where month(date) = 12"))
pv = V.plan_view(st)
check("the plan moves with the new days and still adds to 210,000", not pv["same_as_sheet"] and pv["packets"] == 210000)
check("plan 'sales through 14 Dec' still equals the sheet", V.plan_view(st, through=date(2026, 12, 14))["same_as_sheet"])


def rejected(df):
    try:
        Store().add_rows(df, "test", "bad.csv")
    except FileRejected:
        return True
    return False


good = st.held.copy()
check("a file missing a column is rejected", rejected(good.drop(columns=["qty_sold"])))
x = good.copy(); x.loc[x.index[0], "mrp_gmv"] += 75
check("a file where quantity x MRP is not GMV is rejected", rejected(x))
x = good.copy(); x.loc[x.index[0], "item_id"] = 999
check("a file with an unknown product code is rejected", rejected(x))
check("an empty file is rejected", rejected(good.iloc[0:0]))

print("\n7. Search bar rules")
st = Store()
cases = [
    ("raw material for 50,000 tandoori chicken chips", "materials", {"Tandoori Chicken|chips": 50000}),
    ("how much seasoning for 48168 tandoori chicken chips", "materials", {"Tandoori Chicken|chips": 48168}),
    ("20k shrimp makhana and 10k wasabi chips", "materials", {"Hot Shrimp|makhana": 20000, "Wasabi|chips": 10000}),
    ("5000 schezwan", "materials", {"Schezwan|chips": 5000}),
    ("1,74,096 aglio olio makhana", "materials", {"Aglio Olio|makhana": 174096}),
    ("plan 2.5 lakh packets", "plan", 250000),
    ("production plan", "plan", None),
    ("make 3 lakh packets", "plan", 300000),
    ("what do we need to order", "order", None),
    ("order list", "order", None),
    ("sales of wasabi chips last 7 days", "sales", ("2026-12-08", "2026-12-14")),
    ("aglio olio makhana in december", "sales", ("2026-12-01", "2026-12-14")),
    ("revenue november", "sales", ("2026-11-01", "2026-11-30")),
    ("wasabi 12 dec", "sales", ("2026-12-12", "2026-12-12")),
    ("raw material for the plan", "materials", "plan"),
]
for q, tool, want in cases:
    call = S.parse(q, st)
    ok = call["tool"] == tool
    if ok and tool == "materials" and isinstance(want, dict):
        ok = call["args"]["packets"] == want
    elif ok and tool == "materials":
        ok = call["args"]["mode"] == "plan"
    elif ok and tool == "plan":
        ok = call["args"].get("target") == want
    elif ok and tool == "sales":
        ok = (call["args"].get("start"), call["args"].get("end")) == want
    check(f"'{q}'", ok, str(call))
check("'need 30000 tandoori' asks chips or makhana", S.parse("need 30000 tandoori", st)["tool"] is None)
check("'hello there' is not forced into a calculation", S.answer("hello there", st)["ok"] is False)
ans = S.answer("raw material for 48168 tandoori chicken chips", st)
r5 = ans["view"]["calculator"]["chips"][0]
check("the search answer is the engine's own table", ans["ok"] and close(r5["raw_base_kg"], wc["D5"].value)
      and close(r5["seasoning_kg"], wc["F5"].value))
ans = S.answer("sales of wasabi chips last 7 days", st)
sql_w = one("select sum(qty_sold) from raw where item_id = 10349993 and date between '2026-12-08' and '2026-12-14'")
check("sales answer equals the SQL total", ans["view"]["units"] == int(sql_w))
check("numbers: 50k, 2.5 lakh, 1,74,096", [n[0] for n in S.numbers("50k and 2.5 lakh and 1,74,096")] == [50000, 250000, 174096])

check("answers group digits the Indian way", S.inr(250000) == "2,50,000" and S.inr(174096) == "1,74,096"
      and S.inr(999) == "999" and "2,50,000" in S.answer("plan 2.5 lakh packets", st)["understood"])

print("\n8. The model layer of the search bar (no network: only the checks on what a model may return)")
import ask_model as AM
check("a model's packet call becomes the rules' call",
      AM.to_call("materials", {"mode": "custom", "target": None, "packets": [
          {"flavour": "Wasabi", "product": "chips", "packets": 30000}]}, st)
      == {"tool": "materials", "args": {"mode": "custom", "packets": {"Wasabi|chips": 30000}}})
check("a product that is not sold is refused", AM.to_call("materials", {"mode": "custom", "target": None, "packets": [
    {"flavour": "Wasabi", "product": "makhana", "packets": 30000}]}, st) is None)
check("a made-up flavour is refused", AM.to_call("sales", {"skus": [{"flavour": "Cheese", "product": None}],
                                                              "start": None, "end": None}, st) is None)
check("a packet count that is not a whole positive number is refused",
      all(AM.to_call("materials", {"mode": "custom", "target": None, "packets": [
          {"flavour": "Wasabi", "product": "chips", "packets": n}]}, st) is None for n in (0, -5, 12.5, "30000", None)))
check("a bad date is dropped, a backwards range is refused",
      AM.to_call("sales", {"skus": [], "start": "soon", "end": "2026-12-10"}, st)
      == {"tool": "sales", "args": {"skus": [], "end": "2026-12-10"}}
      and AM.to_call("sales", {"skus": [], "start": "2026-12-10", "end": "2026-12-01"}, st) is None)
check("an unknown tool name is refused", AM.to_call("delete_everything", {}, st) is None)
picked = lambda q, store: {"tool": "plan", "args": {"target": 123456}}
check("the model is asked only when the rules cannot read the prompt",
      S.answer("plan 2.5 lakh packets", st, model=picked)["via"] == "rules"
      and S.answer("hello there", st, model=picked)["via"] == "claude")
def broken(q, store):
    raise RuntimeError("Bedrock is down")
check("if the model fails, the rules' answer stands", S.answer("hello there", st, model=broken)["ok"] is False
      and S.answer("plan 2.5 lakh packets", st, model=broken)["ok"] is True)

print("\n9. Sheet check: dropped workbooks and Fix all")
import shutil
import subprocess
import tempfile
from pathlib import Path

import os
os.environ["LICKLES_SHEETS_DIR"] = tempfile.mkdtemp(prefix="lickles-sheets-test-")   # not runtime/
import sheets as SH
from checks import correct as CO
for key, fname in W.FILES.items():
    check(f"a dropped {fname} is told apart by its tabs", SH.identify((W.DATA / fname).read_bytes()) == key)
def refused(data):
    try:
        SH.identify(data)
    except SH.SheetError:
        return True
    return False
check("a file that is not a workbook is refused", refused(b"name,qty\nchips,3\n"))
if shutil.which("soffice"):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        run = subprocess.run([sys.executable, "-W", "ignore", "-m", "checks.correct", "--out", str(out), "--json"],
                             capture_output=True, text=True, timeout=900)
        fx = __import__("json").loads(run.stdout.strip().splitlines()[-1])
        check("Fix all: 72 cells differ before, 0 in the corrected copies, every formula cell checked",
              fx["before"]["differ"] == 72 and fx["after"]["differ"] == 0 and fx["after"]["unchecked"] == 0
              and fx["after"]["typed_differ"] == 0, str(fx["after"]))
        check("Fix all: tracker and plan corrected, the calculator copied unchanged, plus the change list",
              [f["cells"] > 0 for f in fx["files"]] == [True, True, False]
              and len(list(out.glob("*.xlsx"))) == 4 and (out / fx["change_list"]).exists())
        cp = next(out.glob("*Production Plan*"))
        pf = __import__("openpyxl").load_workbook(cp)["Production"]
        pv = __import__("openpyxl").load_workbook(cp, data_only=True)["Production"]
        check("Fix all adds the rolls block: I7 ('Roll?') holds a live formula worth 656 kg, 1,790 kg in all",
              str(pf["I7"].value).startswith("=") and pv["I7"].value == 656 and pv["I15"].value == 1790
              and pv["I6"].value == CO.ROLL_HEADER and any("Roll?" in a for a in fx["added"]))
        check("Fix all leaves the client's questions alone", len(fx["decisions"]) == 3 and not fx["still_found"]
              and any("stops at" in i["title"] for i in fx["left"]))
        again = Path(tmp) / "again"
        again.mkdir()
        for f in fx["files"]:
            shutil.copy(out / f["name"], again / W.FILES[f["key"]])
        re_res = CO.check_folder(again)
        check("the corrected copies, checked again, have nothing left to fix",
              not any(i.get("auto") for i in re_res["issues"]))
        rt_ = re_res["totals"]
        check("the corrected copies, checked again: the rolls cells are checked too, none differ",
              rt_["unchecked"] == 0 and rt_["formula_checked"] == rt_["formula_ok"])
        env = dict(os.environ, LICKLES_DATA=str(again))
        twice = subprocess.run([sys.executable, "-W", "ignore", "-c",
                                "import json; from engine import workbooks as W; from checks import correct as CO; "
                                "print(json.dumps(CO.plan_additions(W.load())[0]))"],
                               capture_output=True, text=True, timeout=300, env=env)
        check("a second Fix all does not add the rolls block again", twice.stdout.strip() == "{}", twice.stderr[-300:])
else:
    print("  skip  Fix all needs LibreOffice (soffice), which is not installed here")

print("\n10. Dropped workbooks drive the other tabs")
import io
import zipfile
from store import STORE
s2 = Store()
odd = s2.held.iloc[:1].copy()
odd["city"] = "Test city, not in the workbook"
s2.add_rows(odd, "test", "odd.csv")
kept = s2.reload(show_all=True)
check("a reload keeps rows from a fetch or upload that the workbook does not have",
      kept["kept_rows"] == 1 and len(s2.rows) == 1035 and len(s2.batches) == 1)
check("with show_all every workbook day is in, nothing held back", s2.latest == date(2026, 12, 18) and s2.held.empty)

src = W.ORIGINAL / W.FILES["plan"]
part = CO.sheet_parts(src)["Production"]
xml = CO.write_cells(zipfile.ZipFile(src).read(part).decode(), {"B3": (None, 250000)})
tmpf = Path(os.environ["LICKLES_SHEETS_DIR"]) / "plan-250k.xlsx"
CO.rewrite(src, tmpf, {part: xml})
SH.add("plan-250k.xlsx", tmpf.read_bytes())
r = SH.check_pending()
check("a dropped plan with a new target reaches the plan tab",
      r["app"]["runs_on"] == "dropped" and W.DATA == SH.CURRENT and STORE.book.target == 250000
      and V.state_view(STORE)["defaults"]["target"] == 250000 and V.plan_view(STORE)["packets"] >= 250000)
check("without a dropped tracker the starting days stay (sales to 14 Dec)", STORE.latest == date(2026, 12, 14))
SH.add("tracker.xlsx", (W.ORIGINAL / W.FILES["tracker"]).read_bytes())
SH.check_pending()
check("a dropped tracker shows every day it holds (sales to 18 Dec)",
      STORE.latest == date(2026, 12, 18) and STORE.held.empty and SH.dropped() == {"plan", "tracker"})
SH.reset()
check("back to the starting copies: data/real, target 210,000, sales to 14 Dec",
      W.DATA == W.ORIGINAL and STORE.book.target == 210000 and STORE.latest == date(2026, 12, 14)
      and not SH.dropped())
shutil.rmtree(os.environ["LICKLES_SHEETS_DIR"], ignore_errors=True)

print("\n11. Traffic lights")
line = lambda stock, jan, feb: {"stock": stock, "jan": jan, "feb": feb, "need": jan + feb}
check("stock below January is red", St.stock(line(10, 20, 20))["colour"] == "red")
check("stock covering January only is yellow", St.stock(line(25, 20, 20))["colour"] == "yellow")
check("stock covering both months is green", St.stock(line(40, 20, 20))["colour"] == "green")
check("no stock figure is grey", St.stock(line(None, 20, 20))["colour"] == "grey")
check("trend: 20% down is red, 10% down is yellow, flat is green",
      [St.trend({"change": x, "recent": 8, "before": 10})["colour"] for x in (-0.20, -0.10, 0.0)] == ["red", "yellow", "green"])
check("production call: 6 points off is red, 3 is yellow, 1 is green",
      [St.production_call(0.20, x)["colour"] for x in (0.26, 0.17, 0.21)] == ["red", "yellow", "green"])
pr = lambda units, kg: {"units": units, "pi_kg": kg, "pi_pouches": kg * 147, "surplus": kg * 147 - units}
check("pouches: not in the PI is red, short is red, tight is yellow, spare is green",
      [St.pouches(pr(*a))["colour"] for a in ((1000, 0), (20000, 100), (14000, 100), (10000, 100))]
      == ["red", "red", "yellow", "green"])

print("\n12. How the sheets are built (layout review)")
RV = res.get("structure") or {}
by = {i["id"]: i for i in RV.get("items", [])}
check("the layout review runs inside the formula check", not RV.get("error") and len(RV.get("items", [])) >= 5)
check("every finding has a light, a word and a count from the files",
      all(i["colour"] in ("red", "yellow", "grey", "green") and i["word"] and i["found"] for i in RV["items"]))
check("the December block's drifting end row is found (1067 to 1074), and no data row is missed",
      by["ranges"]["colour"] == "yellow" and "1067 to 1074" in by["ranges"]["found"])
check("the tracker's typed years are found in its day formulas", by.get("dates", {}).get("found", "").startswith("320 "))
check("the 15% loss typed as 0.85 inside order formulas is found", "0.85 in 8 formulas" in by["constants"]["found"])
check("only the tracker carries the item code; Hot N Spicy and algio are flagged as other spellings",
      "Only Daily Sales Tracker carries" in by["names"]["found"]
      and any("'hot n spicy'" in e for e in by["names"]["examples"]) and any("'algio'" in e for e in by["names"]["examples"]))
check("a cleaner layout is offered, with a Products and a Settings tab",
      {"Products", "Settings"} <= {t["tab"] for t in RV["layout"]})

print("\n13. Real Blinkit portal: settings, code mail, file readers, allow-list (made-up rows, labelled SYNTHETIC)")
import io as _io
import os as _os
import subprocess as _sp
from datetime import datetime as _dt, timedelta as _td, timezone as _tz
from email.message import EmailMessage
from email.utils import format_datetime

import config as C
import views as _V
from engine import portal_files as PF
from portals import blinkit as BK
from portals import otp as OTP
from portals import robot as R

_saved_env = {k: _os.environ.pop(k, None) for k in ("BLINKIT_MODE", "BLINKIT_LOGIN_EMAIL", "ROBOT_INBOX_USER", "ROBOT_INBOX_APP_PASSWORD")}
check("mode is mock unless BLINKIT_MODE=real", C.blinkit_mode() == "mock")
_os.environ["BLINKIT_MODE"] = "REAL"
check("BLINKIT_MODE=real (any case) turns real mode on", C.blinkit_mode() == "real")
check("real mode names the three settings it still needs, never a value",
      C.real_missing() == ["BLINKIT_LOGIN_EMAIL", "ROBOT_INBOX_USER", "ROBOT_INBOX_APP_PASSWORD"])
check("in real mode the code never comes from the mock's test inbox", R.route_for("blinkit") == "codebox")
R.SETTINGS["blinkit"]["otp_route"] = "test"
check("even if the test inbox was picked before", R.route_for("blinkit") == "codebox")
R.SETTINGS["blinkit"]["otp_route"] = None
check("the real login is saved apart from the mock's", R.session_file("blinkit").name == "blinkit-real.json"
      and R.session_file("bigbasket").name == "bigbasket.json")
try:
    BK.run(None, lambda *a, **k: None, None, "codebox", True, R.SESSIONS, R.DOWNLOADS, R.VIEW)
    stopped = False
except BK.StepFailed as e:
    stopped = "BLINKIT_LOGIN_EMAIL" in str(e)
check("a real run stops before opening a browser when settings are missing", stopped)
_os.environ.pop("BLINKIT_MODE")
check("back in mock mode the mock route and file names return", R.session_file("blinkit").name == "blinkit.json"
      and R.route_for("blinkit") in ("test", "inbox"))
for k, v in _saved_env.items():
    if v is not None:
        _os.environ[k] = v

def _refused(fn):
    try:
        fn()
    except FileRejected:
        return True
    return False

def _mail(sender, subject, body, minutes_ago=0):
    m = EmailMessage()
    m["From"], m["Subject"] = sender, subject
    m["Date"] = format_datetime(_dt.now(_tz.utc) - _td(minutes=minutes_ago))
    m.set_content(body)
    return m
since = _dt.now(_tz.utc) - _td(minutes=2)
good_mail = _mail("SYNTHETIC Portal <noreply@example.test>", "Your OTP", "Use 482913 to sign in.")
check("a new code mail from the right sender gives its code",
      (OTP.match_code(good_mail, since, "noreply@example.test", "otp") or {}).get("code") == "482913")
check("a mail from another sender is skipped", OTP.match_code(good_mail, since, "other@example.test", "") is None)
check("a mail with another subject is skipped", OTP.match_code(good_mail, since, "", "invoice") is None)
check("an old mail is skipped", OTP.match_code(_mail("a@example.test", "OTP", "123456", 10), since) is None)
check("with no filters, any new mail with a 6-digit code counts (robot-only inbox)",
      (OTP.match_code(good_mail, since) or {}).get("code") == "482913")
check("a 7-digit number is not taken for a code", OTP.match_code(_mail("a@example.test", "OTP", "ref 1234567"), since) is None)

sku = book.skus[0]
d0 = max(raw["date"]) + _td(days=1)
syn_sales = pd.DataFrame({"Date": [d0.isoformat()] * 2, "City": ["SYNTHETIC city"] * 2, "Item Id": [sku.item_id] * 2,
                          "Product Id": [1, 2], "Product Name": ["SYNTHETIC"] * 2, "Qty Sold": [3, 2], "Item MRP": [50.0, 50.0],
                          "MRP GMV": [150.0, 100.0], "Total Brand Fund": [0, 0], "Multiplier": [1, 1]})
check("the kind of a file is told from its columns", PF.kind_of(syn_sales) == "sales")
_st = Store()
try:
    _rows, _c = _st.check_file(syn_sales)
    ok = len(_rows) == 2 and all(c["ok"] for c in _c)
except FileRejected as e:
    ok = False
check("sales headers as the portal writes them (Qty Sold, MRP GMV) map to the tracker's names and pass", ok)

def _xlsx(df, title_rows=2):
    buf = _io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame([["SYNTHETIC report title"]] * title_rows).to_excel(w, index=False, header=False, startrow=0)
        df.to_excel(w, index=False, startrow=title_rows)
    return buf.getvalue()
syn_stock = pd.DataFrame({"Backend Facility Name": ["SYNTHETIC A", "SYNTHETIC B", "SYNTHETIC A"],
                          "Item Id": [sku.item_id, sku.item_id, book.skus[1].item_id], "Item Name": ["x", "x", "y"],
                          "Backend Quantity": [40, 20, 0], "Frontend Quantity": [10, 5, 3]})
back = PF.read_table(_xlsx(syn_stock), "soh.xlsx")
check("an Excel file with a title block above the header is read from the header row",
      list(back.columns) == list(syn_stock.columns) and len(back) == 3)
check("a Stock on Hand file is told apart", PF.kind_of(back) == "stock")
srows, schecks = PF.stock_frame(back, {s.item_id for s in book.skus})
check("stock rows pass with quantities as whole numbers", len(srows) == 3 and all(c["ok"] for c in schecks))
odd = syn_stock.copy(); odd.loc[2, "Item Id"] = 999999999
srows2, schecks2 = PF.stock_frame(odd, {s.item_id for s in book.skus})
check("an item code outside the plan is listed and left out, not added",
      len(srows2) == 2 and any(not c["ok"] and "999999999" in c["detail"] for c in schecks2))
for label, bad in (("below zero", {"Backend Quantity": [-1, 20, 0]}), ("not a number", {"Frontend Quantity": ["ten", 5, 3]}),
                   ("missing column", None)):
    df = syn_stock.drop(columns=["Frontend Quantity"]) if bad is None else syn_stock.assign(**bad)
    check(f"a stock file with a quantity {label} is refused", _refused(lambda: PF.stock_frame(df, {s.item_id for s in book.skus})))

today = date(2026, 12, 22)
syn_po = pd.DataFrame({"PO number": ["SYN-1", "SYN-2", "SYN-3", "SYN-4"], "Vendor": ["SYNTHETIC"] * 4,
                       "Facility": ["SYNTHETIC A"] * 4, "Status": ["Created", "Created", "Expired", "Created"],
                       "Order Date": ["01/12/2026"] * 4, "Expiry Date": ["24/12/2026", "28/12/2026", "10/12/2026", "15/01/2027"],
                       "PO Qty": [100, 50, 70, 10], "PO value": [5000.0, 2500.0, 3500.0, 500.0]})
check("a PO file is told apart", PF.kind_of(syn_po) == "po")
pos, pchecks = PF.po_frame(syn_po)
check("PO dates are read day first (24/12/2026 is 24 December)", pos.loc[0, "expiry_date"] == date(2026, 12, 24))
check("an expired PO is not open; the others are", list(pos["open"]) == [True, True, False, True])
lines = pd.DataFrame({"PO number": ["SYN-9", "SYN-9"], "Item Id": [sku.item_id, book.skus[1].item_id], "Status": ["Created"] * 2,
                      "Expiry Date": ["30/12/2026"] * 2, "PO Qty": [30, 12]})
lpos, _ = PF.po_frame(lines)
check("a PO file with one row per item adds up to one PO", len(lpos) == 1 and int(lpos.loc[0, "po_qty"]) == 42 and int(lpos.loc[0, "lines"]) == 2)
check("a PO number twice (one row per PO) is refused", _refused(lambda: PF.po_frame(pd.concat([syn_po, syn_po.head(1)]))))
check("a PO expiry that is not a date is refused", _refused(lambda: PF.po_frame(syn_po.assign(**{"Expiry Date": ["soon", "28/12/2026", "10/12/2026", "15/01/2027"]}))))
check("a file that is none of the three is refused with its columns named",
      _refused(lambda: _st.add_file(pd.DataFrame({"foo": [1]}), "Upload", "x.csv")))

_st.add_file(back, "Upload", "SYNTHETIC_soh.xlsx")
_st.add_file(syn_po, "Upload", "SYNTHETIC_po.xlsx")
PV = _V.portal_view(_st, today=today)
win = St.THRESHOLDS["cover_window_days"]
recent = _st.rows[_st.rows["date"] >= _st.latest - _td(days=win - 1)]
r0 = next(r for r in PV["stock"]["rows"] if r["item_id"] == sku.item_id)
per_day = recent[recent["item_id"] == sku.item_id]["qty_sold"].sum() / win
check("days of cover = (frontend + backend, all facilities) ÷ units a day over 14 days",
      r0["total"] == 75 and r0["facilities"] == 2 and (r0["days"] is None if per_day == 0 else close(r0["days"], round(75 / per_day, 1), 0.051)))
check("the colour follows days of cover", r0["status"]["colour"] == St.cover(None if per_day == 0 else 75 / per_day)["colour"])
check("SKUs missing from the stock file are named", len(PV["stock"]["not_in_file"]) == len(book.skus) - 2)
po_open = PV["po"]["open"]
check("open POs come soonest first, the expired one is left out", [r["po_number"] for r in po_open] == ["SYN-1", "SYN-2", "SYN-4"])
check("PO lights: 2 days left is red, 6 is yellow, 24 is green",
      [r["status_light"]["colour"] for r in po_open] == ["red", "yellow", "green"])
check("cover: under 3 days red, under 7 yellow, else green, no sales grey",
      [St.cover(x)["colour"] for x in (2.9, 6.9, 7.0, None)] == ["red", "yellow", "green", "grey"])
check("a new stock file replaces the last one (a snapshot, not added up)",
      _st.add_stock(back, "Upload", "again.xlsx") and len(_st.stock["rows"]) == 3)

check("the robot may open only sales, stock, PO, report requests and login",
      all(BK.allowed_path(BK.BASE + p) for p in ("/app/sales", "/app/soh", "/app/po", "/app/report-requests", "/login"))
      and not any(BK.allowed_path(BK.BASE + p) for p in ("/app/settings", "/app/assortment", "/app/developers"))
      and not BK.allowed_path("https://example.test/app/sales"))
check("it presses only its own buttons", BK.allowed_button("download_sales", "Download Sales Data")
      and BK.allowed_button("request_data", "Request Data") and BK.allowed_button("download_soh", "Download SOH Data"))
check("and never Add User, uploads or Google sign-in, whatever the key",
      not BK.allowed_button("request_data", "Add User") and not BK.allowed_button("verify", "Sign in with Google")
      and not BK.allowed_button("download_po", "Upload Request") and not BK.allowed_button("unknown", "Request Data"))
_env = {k: v for k, v in _os.environ.items() if k != "LICKLES_START"}
out = _sp.run([sys.executable, "-c", "from store import STORE; print(len(STORE.held), STORE.latest)"],
              env={**_env, "BLINKIT_MODE": "real"}, capture_output=True, text=True).stdout.split()
check("in real mode the app starts from every workbook row, so the first fetch starts after the tracker's last day",
      out[:1] == ["0"] and out[-1] == max(raw["date"]).isoformat(), str(out))

print("\n14. Shark Tank surge planner (the multiple and surge days are assumptions, not a forecast)")
from engine import surge as SG
sg_today, sg_air = date(2026, 12, 24), date(2027, 1, 12)
s14 = Store()
G = V.surge_view(s14, sg_air, 5, 3, today=sg_today)
w0 = s14.latest - _td(days=13)
sql_units = dict(con.sql(f"select item_id, sum(qty_sold) from raw where date >= '{w0}' and date <= '{s14.latest}' group by 1").fetchall())
check("units a day = DuckDB units over the last 14 days / 14, for every SKU",
      all(close(r["per_day"], sql_units.get(r["item_id"], 0) / 14) for r in G["rows"]))
cs = book.case_size
check("extra packets = (multiple - 1) x units a day x surge days, rounded up to whole cases (exact fractions)",
      all(r["extra_packets"] == math.ceil(Fraction(4 * 3 * sql_units.get(r["item_id"], 0), 14 * cs)) * cs for r in G["rows"]))
check("the totals add up the SKU rows",
      G["totals"]["extra_packets"] == sum(r["extra_packets"] for r in G["rows"]) and close(G["totals"]["surge_demand"], sum(r["surge_demand"] for r in G["rows"])))
check("dates: 19 days to airing, stock at Blinkit by 9 Jan",
      G["dates"]["days_to_air"] == 19 and G["dates"]["stock_by"] == "2027-01-09" and G["month"] == "jan")
extra_by = {}
for r in G["rows"]:
    k = book.sku_by_name(r["name"]).key
    extra_by[k] = extra_by.get(k, 0) + r["extra_packets"]
alone = M.calculator(extra_by, book.recipes, book.pack_g, book.loss, True)
mat = {(m["kind"], m["label"]): m for m in G["materials"]}
check("extra oil = the calculator run on the extra packets alone",
      close(mat[("oil", "Oil")]["extra_need"], alone["total"]["oil_kg"]))
check("extra raw makhana and rice chips include the moisture loss, as the Calculator tab does",
      close(mat[("raw_makhana", "Raw makhana")]["extra_need"], alone["purchase"]["makhana"])
      and close(mat[("raw_rice", "Rice chips")]["extra_need"], alone["purchase"]["raw_rice_chips"]))
check("extra seasoning = the calculator's seasoning for the extra packets",
      close(sum(m["extra_need"] for m in G["materials"] if m["group"] == "seasoning"), alone["total"]["seasoning_kg"]))
check("rice chips stay on hold (no stock figure in the sheet)", mat[("raw_rice", "Rice chips")]["hold"])
check("every material's order with the surge is at least the plan-only order",
      all(m["hold"] or m["order_after"] >= m["order_before"] for m in G["materials"]))
check("pouches with the surge = plan packets + extra packets",
      all(x["units"] == r["plan_packets"] + r["extra_packets"] for x, r in zip(G["packaging"]["rows"], G["rows"])))
G1 = V.surge_view(s14, sg_air, 1, 3, today=sg_today)
check("a multiple of 1 adds nothing", G1["totals"]["extra_packets"] == 0 and G1["materials"] == [])
check("with no Stock on Hand file, nothing to send is guessed",
      G["totals"]["send"] is None and all(r["status"]["colour"] == "grey" for r in G["rows"]))
check("a February air date puts the extra in February",
      V.surge_view(s14, date(2027, 2, 3), 5, 3, today=sg_today)["month"] == "feb")
check("an air date outside the plan's two months is flagged",
      not V.surge_view(s14, date(2027, 3, 3), 5, 3, today=sg_today)["in_plan_months"])
def _surge_refused(**kw):
    a = dict(air=sg_air, today=sg_today, multiple=5, surge_days=3); a.update(kw)
    try:
        SG.validate(a["air"], a["today"], a["multiple"], a["surge_days"])
        return False
    except SG.SurgeError:
        return True
check("a past air date, a multiple under 1, no date and 15 surge days are refused",
      _surge_refused(air=date(2026, 12, 1)) and _surge_refused(multiple=0.5) and _surge_refused(air=None) and _surge_refused(surge_days=15))
GS = V.surge_view(_st, sg_air, 5, 3, today=sg_today)
stock_day = date.fromisoformat(_st.stock["when"][:10])
held = _st.stock["rows"].assign(t=lambda d: d["frontend_qty"] + d["backend_qty"]).groupby("item_id")["t"].sum()
okrows = []
for r in GS["rows"]:
    if r["item_id"] in held.index:
        at = max(0.0, held[r["item_id"]] - r["per_day"] * (sg_air - stock_day).days)
        okrows.append(close(r["at_air"], at) and r["send"] == math.ceil(round(max(0.0, r["surge_demand"] - at), 6)))
    else:
        okrows.append(r["at_air"] is None and r["status"]["colour"] == "grey")
check("left by the air date = stock on hand - units a day x days to airing; to send = surge - that, rounded up",
      all(okrows) and len(okrows) == len(book.skus))
_sr = lambda at, per=10.0, surge=150.0: St.surge_stock({"per_day": per, "at_air": at, "on_hand": 1, "surge_demand": surge,
                                                        "day_one": 50.0, "send": max(0, math.ceil(surge - at))}, 3)
check("surge stock: covers the surge green, the first day only yellow, less red, no sales grey",
      [_sr(150)["colour"], _sr(50)["colour"], _sr(49)["colour"], _sr(0, per=0)["colour"]] == ["green", "yellow", "red", "grey"])

print(f"\n{PASSED} passed, {FAILED} failed")
sys.exit(1 if FAILED else 0)
