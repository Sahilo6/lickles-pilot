"""Acceptance checks from demo-spec.md section 6.

Run: python test_logic.py   (or python -m pytest -q)
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

import ask as A
import drivers as D
import generate_data
import logic as L
import normalize as N

HERE = Path(__file__).parent
DATA = HERE / "data"


def _setup():
    if not (DATA / "sku_map.csv").exists():
        generate_data.main(DATA)
    m = L.load_masters(DATA)
    base, reports = N.load_folder(DATA, m.sku_map)
    d91, _ = N.read_many(sorted((DATA / "day_91").glob("*.csv")), m.sku_map, reference=base["date"].max())
    after = N.combine([base, d91])
    return m, base, reports, after


M, BASE, REPORTS, AFTER = _setup()
LV = D.load_levers(DATA)
FX = D.fit(BASE, LV)


def test_normalize_reads_everything():  # criterion 2
    assert len(BASE) == 14_400
    assert all(not r.error for r in REPORTS), [r.error for r in REPORTS]
    assert sum(len(r.unmapped_codes) for r in REPORTS) == 0
    assert sum(r.bad_dates for r in REPORTS) == 0
    assert sum(len(r.unknown_cities) for r in REPORTS) == 0
    assert BASE["date"].min() == pd.Timestamp("2026-09-19")
    assert BASE["date"].max() == pd.Timestamp("2026-12-17")
    assert set(BASE["city"]) == {"Bengaluru", "Mumbai", "Delhi NCR", "Hyderabad"}
    im = BASE[BASE["platform"] == "Swiggy Instamart"]
    assert im["date"].dt.year.eq(2026).all()


def test_yearless_dates_across_new_year():  # criterion 2, the Dec -> Jan case
    s = pd.Series(["29-Dec", "30-Dec", "31-Dec", "01-Jan", "02-Jan"])
    got = N.parse_yearless(s, pd.Timestamp("2027-01-02"))
    assert got.tolist() == list(pd.date_range("2026-12-29", "2027-01-02"))


def test_units_reconcile_with_raw_files():  # criterion 3
    raw = 0
    raw += pd.read_csv(DATA / "blinkit_sales.csv")["qty_sold"].sum()
    raw += pd.read_csv(DATA / "instamart_sales.csv")["Units"].sum()
    raw += pd.read_csv(DATA / "zepto_sales.csv")["units_sold"].sum()
    raw += pd.read_csv(DATA / "flipkart_minutes_sales.csv", skiprows=3)["Qty"].sum()
    raw += pd.read_csv(DATA / "bbnow_sales.csv").dropna(how="all")["sale_qty"].sum()
    assert int(raw) == int(BASE["units"].sum())


def test_stockout_rate():  # criterion 4: days with nothing on the shelf
    f = L.with_flags(BASE)
    rate = f["fully_out"].mean()
    assert 0.02 <= rate <= 0.06, rate


def _top(alerts, n=8):
    return alerts.head(n)


def _planted_in_top8(sales, days_out):
    a = _top(L.all_alerts(sales, M))
    peri = a[(a["internal_code"] == "LK-MK-PERI") & (a["platform"] == "Blinkit") & (a["city"] == "Bengaluru")]
    assert len(peri) == 1, a
    assert peri.iloc[0]["what is wrong"] == f"Out of stock {days_out} days"
    assert "1,400 units in warehouse" in peri.iloc[0]["suggested action"]
    assert "BLK-2291" in peri.iloc[0]["suggested action"]
    assert ((a["type"] == "Near expiry") & (a["internal_code"] == "LK-RC-TRUF")).any(), a
    po = a[(a["type"] == "PO at risk") & a["what is wrong"].str.contains("IM-2307")]
    assert len(po) == 1, a
    return a


def test_planted_alerts_before_upload():  # criterion 5, data to 17 Dec
    a = _planted_in_top8(BASE, 2)
    assert a.iloc[0]["internal_code"] == "LK-MK-PERI"


def test_planted_alerts_after_upload():  # criterion 5, demo state: data to 18 Dec
    a = _planted_in_top8(AFTER, 3)
    # Demo script order: Peri Peri stockout, then Truffle batch, then Instamart PO.
    assert a["type"].head(3).tolist() == ["Low stock", "Near expiry", "PO at risk"]
    assert "24 days" in a.iloc[1]["what is wrong"]
    assert "expires in 2 days" in a.iloc[2]["what is wrong"]


def test_production_suggestions():  # criterion 6
    for sales in (BASE, AFTER):
        plan = L.production_plan(sales, M).set_index("internal_code")
        assert plan.loc["LK-MK-BUTG", "suggestion"].startswith("Make"), plan.loc["LK-MK-BUTG"]
        assert plan.loc["LK-RC-WASA", "suggestion"].startswith("Do not produce"), plan.loc["LK-RC-WASA"]


def test_estimate_ignores_stockout_days():  # criterion 7
    key = ("LK-MK-PERI", "Blinkit", "Bengaluru")
    fc = L.series_forecast(AFTER).set_index(L.SERIES).loc[key, "demand"] / L.HORIZON
    f = L.with_flags(AFTER)
    s = f[(f["internal_code"] == key[0]) & (f["platform"] == key[1]) & (f["city"] == key[2]) & ~f["sold_out"]]
    ref = s.sort_values("date").tail(14)["units"].mean()
    assert fc > 0
    assert abs(fc - ref) / ref <= 0.25, (fc, ref)


def test_missing_column_is_readable():  # criterion 9
    text = (DATA / "zepto_sales.csv").read_text()
    df = pd.read_csv(io.StringIO(text)).drop(columns=["soh"])
    src = io.BytesIO(df.to_csv(index=False).encode())
    src.name = "zepto_sales.csv"
    sales, reports = N.read_many([src], M.sku_map)
    assert len(sales) == 0
    assert reports[0].error.startswith("zepto_sales.csv (Zepto): missing column 'soh'"), reports[0].error


def test_excel_download():  # criterion 10
    import openpyxl

    public = lambda d: d[[c for c in d.columns if not c.startswith("_")]]
    data = L.workbook({"Today": AFTER.head(20), "Alerts": public(L.all_alerts(AFTER, M)),
                       "Production plan": public(L.production_plan(AFTER, M))})
    wb = openpyxl.load_workbook(io.BytesIO(data))
    assert wb.sheetnames == ["Today", "Alerts", "Production plan"]
    assert [c.value for c in wb["Production plan"][1]][:2] == ["product", "internal_code"]
    assert wb["Alerts"].max_row > 3


def test_generator_is_deterministic(tmp_path=None):  # criterion 1
    import hashlib
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        generate_data.main(Path(d))
        for f in sorted(DATA.glob("*.csv")):
            a = hashlib.sha256(f.read_bytes()).hexdigest()
            b = hashlib.sha256((Path(d) / f.name).read_bytes()).hexdigest()
            assert a == b, f.name


def test_drivers_recover_planted_effects():  # Grow sales: the method finds what was planted
    G = generate_data
    assert abs(FX.rank_elasticity - G.RANK_ELASTICITY) <= 0.15 * abs(G.RANK_ELASTICITY), FX
    assert abs(FX.discount_coef - G.DISCOUNT_COEF) <= 0.15 * G.DISCOUNT_COEF, FX
    assert abs(FX.festival["Diwali week"] - 1.5) <= 0.1, FX
    assert abs(FX.festival["Week after Diwali"] - 0.85) <= 0.1, FX
    assert abs(FX.ad_rank_k + G.AD_RANK_K) <= 0.3 * G.AD_RANK_K, FX  # attenuated by the #1 floor
    curve = D.rank_curve(BASE, LV)
    assert curve["sales index"].iloc[0] > curve["sales index"].iloc[-1] + 25


def test_what_if_moves_the_right_way():
    key = ("LK-MK-BUTG", "Blinkit", "Delhi NCR")
    b = D.baseline(BASE, LV, key)
    more_ads = D.scenario(FX, LV, key, b, b["discount"], b["spend"] + 1000)
    assert more_ads["after"]["rank"] < b["rank"] and more_ads["after"]["units"] > b["units"]
    disc = D.scenario(FX, LV, key, b, b["discount"] + 0.2, b["spend"])
    assert disc["after"]["units"] > b["units"] and disc["after"]["unit_margin"] < disc["before"]["unit_margin"]
    costlier = D.scenario(FX, LV, key, b, b["discount"], b["spend"], cogs=80)
    assert costlier["after"]["profit"] < costlier["before"]["profit"]
    w = D.waterfall(LV, "LK-MK-PERI", "Blinkit", 0.0)
    assert abs(w["price"] - w["platform_cut"] - w["cogs"] - w["logistics"] - w["profit"]) < 1e-9
    opps = D.opportunities(BASE, LV, FX)
    assert len(opps) and opps["extra profit/day"].is_monotonic_decreasing


def test_alert_mentions_search_and_wasted_ads():
    a = L.all_alerts(AFTER, M, LV.ads, LV.ranks)
    top = a.iloc[0]
    assert top["internal_code"] == "LK-MK-PERI"
    assert "hidden from search" in top["what is wrong"] and "empty shelf" in top["what is wrong"]
    assert top["suggested action"].startswith("Pause ads")


def test_po_status_update_changes_alert():
    pos = M.pos.copy()
    pos.loc[pos["po_id"] == "BLK-2291", "status"] = "Dispatched"
    m2 = L.Masters(M.sku_map, M.warehouse, pos, M.params)
    a = L.all_alerts(AFTER, m2)
    peri = a[(a["internal_code"] == "LK-MK-PERI") & (a["platform"] == "Blinkit") & (a["city"] == "Bengaluru")]
    assert "on its way" in peri.iloc[0]["suggested action"]


def test_ask_questions_answer():
    plan = L.production_plan(AFTER, M)
    for q, fn in A.QUESTIONS.items():
        text, table, sql = fn(AFTER, M, LV, plan)
        assert text and len(table) and sql, q


def test_ask_queries_match_a_separate_calculation():
    """The page says every number comes from the query. Check each query against pandas."""
    plan = L.production_plan(AFTER, M)
    last = AFTER["date"].max()
    win = lambda days: AFTER[AFTER["date"] > last - pd.Timedelta(days=days)]
    ask = lambda fn: fn(AFTER, M, LV, plan)[1]

    t = ask(A.top_products).set_index("product")["units"]
    assert t.to_dict() == win(7).groupby("product")["units"].sum().to_dict()

    f = L.with_flags(win(30))
    t = ask(A.stockout_cities).set_index("city")["days_out"]
    assert t.to_dict() == f.groupby("city")["fully_out"].sum().astype(int).to_dict()

    recent = win(14).groupby("platform")["units"].sum()
    prior = AFTER[(AFTER["date"] <= last - pd.Timedelta(days=14)) & (AFTER["date"] > last - pd.Timedelta(days=28))]
    growth = (100 * (recent / prior.groupby("platform")["units"].sum() - 1)).round(1)
    t = ask(A.platform_growth).set_index("platform")["change %"]
    assert t.to_dict() == growth.to_dict()
    assert t.index.tolist() == (recent / prior.groupby("platform")["units"].sum()).sort_values(ascending=False).index.tolist()

    f = L.with_flags(win(7)).merge(LV.ads, on=["date"] + L.SERIES)
    wasted = f[f["fully_out"] & (f["ad_spend"] > 0)]["ad_spend"].sum()
    assert abs(ask(A.ads_on_empty_shelf)["wasted"].sum() - wasted) < 1e-6

    t = ask(A.what_to_make)
    ref = plan[plan["suggestion"].str.startswith(("Make", "Do not"))]
    assert t["product"].tolist() == ref["product"].tolist()

    r = LV.ranks[LV.ranks["date"] <= last].dropna(subset=["rank"])
    a = r[r["date"] > last - pd.Timedelta(days=7)].groupby(L.SERIES)["rank"].mean()
    b = r[(r["date"] <= last - pd.Timedelta(days=7)) & (r["date"] > last - pd.Timedelta(days=14))].groupby(L.SERIES)["rank"].mean()
    lost = (a - b).dropna().round(1).sort_values(ascending=False)
    assert ask(A.rank_slipping)["places lost"].tolist() == lost.head(5).tolist()


def _blinkit_file(rows: list[str], name="blinkit_test.csv"):
    head = "date,item_id,item_name,city,qty_sold,mrp,gmv,inventory_at_end_of_day"
    src = io.BytesIO(("\n".join([head] + rows) + "\n").encode())
    src.name = name
    return src


def test_two_names_for_one_city_are_added_not_dropped():
    code = M.sku_map["blinkit_id"].iloc[0]
    sales, reps = N.read_many([_blinkit_file([
        f"2026-12-18,{code},x,Mumbai,10,130,1300,50",
        f"2026-12-18,{code},x,Thane,7,130,910,20",
    ])], M.sku_map)
    assert len(sales) == 1 and sales.iloc[0]["city"] == "Mumbai"
    assert sales.iloc[0]["units"] == 17 and sales.iloc[0]["closing_stock"] == 70
    assert reps[0].merged_rows == 1 and any("Thane into Mumbai" in n for n in reps[0].notes())


def test_blank_or_comma_numbers_are_never_read_as_zero():
    code = M.sku_map["blinkit_id"].iloc[0]
    sales, reps = N.read_many([_blinkit_file([
        f'2026-12-18,{code},x,Mumbai,10,130,"1,300.00","1,200"',
        f"2026-12-18,{code},x,Bengaluru,5,130,650,",
    ])], M.sku_map)
    assert sales["city"].tolist() == ["Mumbai"], sales
    assert sales.iloc[0]["closing_stock"] == 1200 and sales.iloc[0]["sales_value"] == 1300
    assert reps[0].bad_numbers == 1 and "blank or not a number" in reps[0].notes()[0]


def test_unshippable_batch_does_not_delay_the_next_one():
    code = "LK-RC-TRUF"
    today = L.as_of(AFTER)
    rate = L.daily_rate(AFTER).groupby("internal_code")["rate"].sum()[code]
    shelf = L.latest_stock(AFTER).groupby("internal_code")["closing_stock"].sum()[code]
    sellable = 30  # the good batch has 30 days before the cut-off
    good_qty = int(rate * sellable - shelf) - 10  # sells in time, if nothing unshippable stands in front
    assert good_qty > 0
    wh = pd.DataFrame({
        "internal_code": [code, code], "batch_id": ["OLD", "GOOD"],
        "mfg_date": [today - pd.Timedelta(days=150)] * 2,
        "expiry_date": [today + pd.Timedelta(days=L.MIN_SHELF_DAYS - 5),
                        today + pd.Timedelta(days=L.MIN_SHELF_DAYS + sellable)],
        "qty": [600, good_qty]})
    a = L.expiry_alerts(AFTER, L.Masters(M.sku_map, wh, M.pos, M.params))
    flagged = a["what is wrong"].str.extract(r"Batch (\w+)")[0].tolist()
    assert flagged == ["OLD"], a["what is wrong"].tolist()


def test_resent_file_with_the_same_name_is_read_again():
    from fastapi.testclient import TestClient

    import server

    c = TestClient(server.app)
    c.post("/api/reset")
    f = sorted((DATA / "day_91").glob("blinkit*.csv"))[0]
    text = f.read_text(encoding="utf-8")
    c.post(f"/api/upload?name={f.name}", content=text.encode())
    units1 = c.get("/api/state").json()["kpis"]["units"]
    lines = text.splitlines()
    cells = lines[1].split(",")
    cells[4] = str(int(cells[4]) + 100)  # qty_sold on the first row, corrected
    c.post(f"/api/upload?name={f.name}", content="\n".join([lines[0], ",".join(cells)] + lines[2:]).encode())
    units2 = c.get("/api/state").json()["kpis"]["units"]
    c.post("/api/reset")
    assert units2 == units1 + 100, (units1, units2)


def test_fetch_robot_end_to_end():  # real Playwright browser against the mock portals
    import tempfile
    import urllib.request
    from datetime import date

    import fetcher
    import mock_portal

    url = mock_portal.start(8799)
    with tempfile.TemporaryDirectory() as d:
        res = fetcher.fetch(date(2026, 12, 18), date(2026, 12, 18), url, out_dir=Path(d))
        assert all(r["ok"] for r in res) and len(res) == 5, res
        sales, reports = N.read_many([r["file"] for r in res], M.sku_map, reference=BASE["date"].max())
        assert len(sales) == 160 and not any(r.error for r in reports)
        assert sales["date"].eq(pd.Timestamp("2026-12-18")).all()
        urllib.request.urlopen(f"{url}/_admin/break?slug=zepto&on=1").read()
        try:
            res = fetcher.fetch(date(2026, 12, 18), date(2026, 12, 18), url, ["zepto"], out_dir=Path(d) / "b")
            _, reports = N.read_many([res[0]["file"]], M.sku_map)
            assert "missing column 'soh'" in reports[0].error
        finally:
            urllib.request.urlopen(f"{url}/_admin/break?slug=zepto&on=0").read()


def test_web_api():
    """The web front end's API returns the same numbers as the logic, and edits flow through."""
    from fastapi.testclient import TestClient

    import server

    c = TestClient(server.app)
    c.post("/api/reset")
    st = c.get("/api/state").json()
    top = st["alerts"][0]
    assert top["code"] == "LK-MK-PERI" and top["platform"] == "Blinkit" and top["ads_running"], top
    assert sum(a["at_risk"] for a in st["alerts"]) == int(L.all_alerts(BASE, M, LV.ads, LV.ranks)["₹ at risk"].sum())
    assert c.post("/api/po", json={"po_id": "BLK-2291", "status": "Dispatched"}).json()["ok"]
    st2 = c.get("/api/state").json()
    assert "on its way" in st2["alerts"][0]["action"] and st2["audit"][0]["what"] == "PO BLK-2291"
    g = c.get("/api/grow").json()
    d = g["default"]
    w = c.post("/api/whatif", json={"code": d["key"][0], "platform": d["key"][1], "city": d["key"][2],
                                    "discount": d["discount"], "spend": d["spend"]}).json()
    assert round(w["after"]["profit"] - w["before"]["profit"]) == g["opportunities"][0]["extra profit/day"]
    for q in c.get("/api/questions").json():
        assert c.get("/api/ask", params={"q": q}).json()["text"]
    assert c.get("/api/excel").status_code == 200
    c.post("/api/reset")


if __name__ == "__main__":
    tests = [(n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}: {str(e)[:500]}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
