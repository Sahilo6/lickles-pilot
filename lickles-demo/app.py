"""Quick-commerce ops demo on sample data. Run: streamlit run app.py"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import ask as A
import drivers as D
import logic as L
import normalize as N

HERE = Path(__file__).parent
DATA = HERE / "data"
TITLE = "Quick-commerce ops demo (sample data)"
RED = "background-color: #f8d0d0; color: #8a1c1c; font-weight: 600"
STATUSES = ["Not dispatched", "Appointment not booked", "Appointment booked", "Dispatched", "Delivered"]

st.set_page_config(page_title=TITLE, layout="wide")

if not (DATA / "sku_map.csv").exists():
    import generate_data

    generate_data.main(DATA)


@st.cache_data
def load_base():
    masters = L.load_masters(DATA)
    sales, reports = N.load_folder(DATA, masters.sku_map)
    return masters, sales, reports, D.load_levers(DATA)


@st.cache_data
def read_files(files: tuple[tuple[str, bytes], ...], _sku_map: pd.DataFrame, reference: pd.Timestamp):
    srcs = []
    for name, data in files:
        b = io.BytesIO(data)
        b.name = name
        srcs.append(b)
    return N.read_many(srcs, _sku_map, reference=reference)


@st.cache_data
def fit_drivers(sales: pd.DataFrame, _lv: D.Levers, key: str):
    return D.fit(sales, _lv)


@st.cache_resource
def mock_portals() -> str:
    import mock_portal

    return mock_portal.start()


masters0, base, base_reports, lv = load_base()
ss = st.session_state
ss.setdefault("fetched", {})      # file name -> bytes, from the fetch robot
ss.setdefault("fetch_log", [])
ss.setdefault("audit", [])        # PO edits

# ---------------- settings and sidebar ----------------
st.sidebar.header("Data in")
uploads = st.sidebar.file_uploader(
    "Or drop portal exports here by hand", type="csv", accept_multiple_files=True,
    help="Any of the five portal exports. Columns and date formats are recognised automatically.",
)
st.sidebar.subheader("Settings")
L.MIN_SHELF_DAYS = st.sidebar.number_input(
    "Minimum shelf life platforms accept (days)", 15, 150, 60, 5,
    help="Stock with less shelf life left than this can't go to the platforms. Set it per the real contracts.")

files = tuple(ss["fetched"].items()) + tuple((u.name, u.getvalue()) for u in uploads or [])
reports = list(base_reports)
sales = base
if files:
    new, new_reports = read_files(files, masters0.sku_map, base["date"].max())
    reports += new_reports
    if len(new):
        sales = N.combine([base, new])

# PO status edits from the Alerts tab (applied before anything is computed).
open_pos = masters0.pos[masters0.pos["status"] != "Delivered"].sort_values("po_id").reset_index(drop=True)
masters = L.Masters(masters0.sku_map, masters0.warehouse, masters0.pos.copy(), masters0.params)
edits = ss.get("po_editor", {}).get("edited_rows", {})
for idx, change in edits.items():
    if "status" in change:
        po_id = open_pos.loc[int(idx), "po_id"]
        old = open_pos.loc[int(idx), "status"]
        masters.pos.loc[masters.pos["po_id"] == po_id, "status"] = change["status"]
        if not any(a["PO"] == po_id and a["to"] == change["status"] for a in ss["audit"]):
            ss["audit"].append({"time": datetime.now().strftime("%H:%M:%S"), "PO": po_id, "from": old,
                                "to": change["status"], "by": "you (demo)"})

errors = [r for r in reports if r.error]
for r in errors:
    st.sidebar.error(r.error)
status = sales.groupby("platform").agg(rows=("units", "size"), latest=("date", "max"))
st.sidebar.subheader("Platforms")
for plat in N.PORTALS:
    if plat in status.index:
        s = status.loc[plat]
        st.sidebar.markdown(f"✅ **{plat}**: {s['rows']:,} rows, latest {s['latest']:%d %b}")
    else:
        st.sidebar.markdown(f"❌ **{plat}**: no data")
unmapped = sorted({c for r in reports for c in r.unmapped_codes})
bad_dates = sum(r.bad_dates for r in reports)
cities = sorted({c for r in reports for c in r.unknown_cities})
st.sidebar.subheader("Data health")
if not unmapped and not bad_dates and not cities and not errors:
    st.sidebar.success("All files read, 0 unmapped codes")
else:
    if unmapped:
        st.sidebar.warning(f"{len(unmapped)} product code(s) not in the SKU map: {', '.join(unmapped)}")
    if bad_dates:
        st.sidebar.warning(f"{bad_dates} row(s) with a date that couldn't be read (skipped)")
    if cities:
        st.sidebar.warning(f"Unknown city name(s): {', '.join(cities)}")

# ---------------- computed views ----------------
today = L.as_of(sales)
yday = sales["date"].max()
alerts = L.all_alerts(sales, masters, lv.ads, lv.ranks)
plan = L.production_plan(sales, masters)
message = L.morning_message(sales, masters, alerts, plan)
y = sales[sales["date"] == yday]
fx = fit_drivers(sales, lv, f"{len(sales)}-{yday}")


def pivot_today(city: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = y if city == "All cities" else y[y["city"] == city]
    units = d.pivot_table(index="product", columns="platform", values="units", aggfunc="sum", fill_value=0)
    out = d.assign(zero=d["closing_stock"] <= 0).pivot_table(
        index="product", columns="platform", values="zero", aggfunc="any", fill_value=False
    )
    order = [p for p in N.PORTALS if p in units.columns]
    return units[order], out.reindex(index=units.index, columns=order, fill_value=False)


def public(df: pd.DataFrame) -> pd.DataFrame:
    return df[[c for c in df.columns if not c.startswith("_") and c != "internal_code"]]


def rupees(v: float) -> str:
    return f"₹{v:,.0f}"


# ---------------- header ----------------
left, right = st.columns([4, 1])
left.title(TITLE)
left.caption(f"Data up to {yday:%a %d %b %Y}. Showing the view for {today:%a %d %b}. All numbers are made up.")
units_all, _ = pivot_today("All cities")
right.download_button(
    "Download as Excel",
    L.workbook({"Today": units_all.reset_index(), "Alerts": public(alerts), "Production plan": public(plan)}),
    file_name=f"ops_view_{today:%Y-%m-%d}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True,
)

t_fetch, t_today, t_alerts, t_plan, t_grow, t_ask = st.tabs(
    ["Fetch from portals", "Today", "Alerts", "Production plan", "Grow sales", "Ask"])

# ---------------- Fetch ----------------
with t_fetch:
    st.info("The robot is real. The portals are local **mock copies** (login, OTP, date picker, download), "
            "because we don't have access to the real ones yet. With your OK, the same robot points at your portals.")
    base_url = mock_portals()
    last_avail = pd.Timestamp("2026-12-18").date()
    default = min((yday + pd.Timedelta(days=1)).date(), last_avail)
    c1, c2 = st.columns([2, 3])
    with c1:
        rng_dates = st.date_input("Dates to fetch", value=(default, default), min_value=base["date"].min().date(),
                                  max_value=last_avail, format="DD/MM/YYYY")
        portals = st.multiselect("Portals", list(N.PORTALS), default=list(N.PORTALS))
        show = st.checkbox("Show the browser while it works", help="Opens a real Chrome window on this computer.")
        broken = st.checkbox("Simulate: Zepto changed its export layout", key="broken")
        try:
            urllib.request.urlopen(f"{base_url}/_admin/break?slug=zepto&on={int(broken)}", timeout=2).read()
        except Exception:
            pass
        go = st.button("Fetch now", type="primary", key="fetch")
    with c2:
        st.markdown(
            "**What the robot does for each portal**\n"
            "1. Opens the seller portal and logs in with the saved credentials\n"
            "2. Waits for the login-code email and types the code\n"
            "3. Picks your dates and downloads the sales and inventory report\n"
            "4. Checks every column and product code, then adds the rows to the system\n\n"
            "In the live system this runs by itself every morning at 7:00, and you get a message if a portal fails."
        )
    if go:
        start, end = (rng_dates if isinstance(rng_dates, tuple) and len(rng_dates) == 2 else (rng_dates, rng_dates))
        slugs = [s for s, n in __import__("mock_portal").SLUGS.items() if n in portals]
        cmd = [sys.executable, str(HERE / "fetcher.py"), "--from", f"{start}", "--to", f"{end}",
               "--base-url", base_url, "--portals", *slugs] + (["--show-browser"] if show else [])
        results = []
        with st.status(f"Fetching {start:%d %b} to {end:%d %b} from {len(slugs)} portals...", expanded=True) as box:
            proc = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in proc.stdout:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "ok" in ev:
                    results.append(ev)
                    st.write(("✅ " if ev["ok"] else "❌ ") + f"**{ev['portal']}**: "
                             + (f"downloaded in {ev['seconds']}s" if ev["ok"] else ev["error"]))
                else:
                    st.write(f"{ev['portal']}: {ev['step']}")
            proc.wait()
            got = [r for r in results if r["ok"]]
            for r in got:
                p = Path(r["file"])
                _, check = N.read_many([p], masters0.sku_map, reference=base["date"].max())
                # A file that fails the checks never replaces a good one; it's kept to show the error.
                name = p.name if not check[0].error else p.name.replace(".csv", "_REJECTED.csv")
                ss["fetched"][name] = p.read_bytes()
            box.update(label=f"Fetched {len(got)} of {len(slugs)} portals", state="complete" if got else "error")
        ss["fetch_log"].insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "dates": f"{start:%d %b}-{end:%d %b}",
                                   "portals ok": f"{len(got)}/{len(slugs)}"})
        st.rerun()
    if ss["fetched"]:
        rows = []
        for r in reports:
            if r.file in ss["fetched"]:
                rows.append({"file": r.file, "platform": r.platform or "?", "rows added": r.rows,
                             "latest date": f"{r.latest:%d %b}" if r.latest is not None else "",
                             "check": "✅ OK" if not r.error else "❌ " + r.error})
        st.subheader("Downloaded and checked")
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        if st.button("Clear fetched files"):
            ss["fetched"] = {}
            st.rerun()
    if ss["fetch_log"]:
        st.caption("Runs this session: " + " · ".join(f"{r['time']} ({r['dates']}, {r['portals ok']})"
                                                       for r in ss["fetch_log"]))
    with st.expander("What changes for the real portals"):
        st.markdown(
            "- **Your OK first.** A robot on your seller login must be allowed by you and by each portal's terms. "
            "Where a portal can email a scheduled report, we use that instead and skip the robot.\n"
            "- **Login codes.** Here the code comes from a fake inbox. For real: a shared ops inbox the system can "
            "read, or the robot pings your team on WhatsApp to type the code.\n"
            "- **Passwords** live in an encrypted secrets store, never in a sheet or in code.\n"
            "- **When a portal changes**, the check step catches it (tick the Zepto box above to see it) and the "
            "other portals still go through.")

# ---------------- Today ----------------
with t_today:
    last = L.latest_stock(sales)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Units sold {yday:%d %b}", f"{int(y['units'].sum()):,}")
    c2.metric(f"Sales value {yday:%d %b}", f"₹{y['sales_value'].sum() / 1e5:.2f} lakh")
    c3.metric("Out of stock now", f"{int((last['closing_stock'] <= 0).sum())}",
              help="Product × platform × city combinations with zero stock at the end of the latest day")
    c4.metric("Sales lost to stockouts, 30 days", f"₹{L.lost_sales_30d(sales, masters) / 1e5:.2f} lakh",
              help="Estimated from each item's normal daily sales on the days it was sold out")

    city = st.selectbox("City", ["All cities"] + sorted(sales["city"].unique()), label_visibility="collapsed")
    units, zero = pivot_today(city)
    styled = units.style.apply(lambda _: zero.map(lambda z: RED if z else ""), axis=None).format("{:,}")
    st.dataframe(styled, use_container_width=True)
    st.caption(f"Units sold on {yday:%d %b}. Red = out of stock at the end of the day"
               + (" in at least one city." if city == "All cities" else "."))

    recent = sales[sales["date"] > yday - pd.Timedelta(days=30)]
    chart = recent.pivot_table(index="date", columns="platform", values="units", aggfunc="sum")
    st.subheader("Units sold per day, last 30 days")
    st.line_chart(chart[[p for p in N.PORTALS if p in chart.columns]])

# ---------------- Alerts ----------------
with t_alerts:
    st.subheader("Morning message")
    st.code(message, language=None)
    st.subheader(f"{len(alerts)} alerts, most urgent first")
    show_alerts = public(alerts).copy()
    show_alerts["₹ at risk"] = show_alerts["₹ at risk"].map(lambda v: f"₹{int(v):,}")
    st.dataframe(show_alerts, use_container_width=True, hide_index=True)
    st.caption(
        "₹ at risk: for a stockout, normal daily sales × (days out + 14); for low stock, the sales the shelf "
        f"would miss over 14 days; near expiry, the value of units that won't sell before the {L.MIN_SHELF_DAYS}-day "
        "cut-off; for a PO, its value."
    )
    st.subheader("Open POs: update a status")
    st.caption("Change a status and the alerts above update straight away. Every change is logged.")
    st.data_editor(
        open_pos[["po_id", "platform", "city", "internal_code", "qty", "expected_delivery", "po_expiry", "status"]],
        key="po_editor", hide_index=True, use_container_width=True, disabled=["po_id", "platform", "city",
        "internal_code", "qty", "expected_delivery", "po_expiry"],
        column_config={"status": st.column_config.SelectboxColumn("status", options=STATUSES, required=True),
                       "expected_delivery": st.column_config.DateColumn(format="DD MMM"),
                       "po_expiry": st.column_config.DateColumn(format="DD MMM")},
    )
    if ss["audit"]:
        st.markdown("**Change log**")
        st.dataframe(pd.DataFrame(ss["audit"]), hide_index=True, use_container_width=True)

# ---------------- Production plan ----------------
with t_plan:
    st.info("Estimate, not a forecast yet. The pilot tests this against your real history.")
    st.dataframe(public(plan), use_container_width=True, hide_index=True)
    with st.expander("How is this calculated?"):
        st.markdown(
            f"""
1. **Demand for the next 14 days.** For every product, platform and city, take the average sales for each
   weekday over the last 4 weeks, then add up the next 14 days. Days when a product was out of stock are
   left out, because zero sales on those days does not mean zero demand.
2. **What you have.** Stock on the platforms + warehouse stock with more than {L.MIN_SHELF_DAYS} days of shelf
   life left + batches already in production. A 25% safety buffer is added on top of demand.
3. **What to make.** If demand plus buffer is more than what you have, round the gap up to whole batches and
   start early enough for the batch to be ready (5 days here) before stock runs out. If there's more than
   45 days of stock, don't make any.

Batch sizes, lead time and shelf life here are guesses for the demo.
"""
        )

# ---------------- Grow sales ----------------
with t_grow:
    st.info("Learned from 90 days of sample data. On your data the same method gives your own numbers, and we "
            "confirm the big ones with a small test in one city before you spend on them.")
    curve = D.rank_curve(sales, lv)
    top2 = int(curve.loc[0, "sales index"]) - 100
    dip = D.post_stockout_dip(sales, lv)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("In the top 2 search results", f"{top2:+d}% sales", help="Against that item's normal day")
    c2.metric("10% discount", f"{(pow(2.718281828, fx.discount_coef * 0.10) - 1) * 100:+.0f}% units",
              help="Before counting what the discount costs you")
    c3.metric("Ads at ₹1,000/day", f"{-fx.ad_rank_k * 2.3979:.1f} places up",
              help="How far up the search results that budget moves an item, on average")
    c4.metric("5 days after a stockout", f"{(dip - 1) * 100:+.0f}% sales",
              help="The item drops in search while it's out, and takes days to climb back")

    left_c, right_c = st.columns([2, 3])
    with left_c:
        st.markdown("**Sales by search position** (100 = an item's normal day)")
        order = curve["search position"].tolist()
        bars = alt.Chart(curve).mark_bar(color="#2F7D5B").encode(
            x=alt.X("search position:N", sort=order, title="Search position", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("sales index:Q", title="Sales index"),
            tooltip=["search position", "sales index", "days"])
        rule = alt.Chart(pd.DataFrame({"y": [100]})).mark_rule(color="#888", strokeDash=[4, 4]).encode(y="y:Q")
        st.altair_chart(bars + rule, use_container_width=True)
    with right_c:
        st.markdown("**What-if: change the discount, ads or costs for one item**")
        opps = D.opportunities(sales, lv, fx)
        names = dict(zip(masters.sku_map["product_name"], masters.sku_map["internal_code"]))
        dk = opps.loc[0, "_key"] if len(opps) else ("LK-MK-PERI", "Zepto", "Bengaluru")
        prods = list(names)
        a1, a2, a3 = st.columns(3)
        prod = a1.selectbox("Product", prods, index=prods.index(L.name_of(masters)[dk[0]]))
        plat = a2.selectbox("Platform", list(N.PORTALS), index=list(N.PORTALS).index(dk[1]))
        cty = a3.selectbox("City", sorted(sales["city"].unique()), index=sorted(sales["city"].unique()).index(dk[2]))
        key = (names[prod], plat, cty)
        b = D.baseline(sales, lv, key)
        w0 = D.waterfall(lv, key[0], plat, b["discount"])
        # Open on the best move found below; any other item opens at today's settings.
        d0, s0 = (opps.loc[0, "_discount"], opps.loc[0, "_spend"]) if len(opps) and key == tuple(dk) else (
            b["discount"], b["spend"])
        b1, b2, b3, b4 = st.columns(4)
        disc = b1.slider("Discount %", 0, 30, int(round(d0 * 100)), 5) / 100
        spend = b2.slider("Ads ₹/day", 0, 3000, int(round(s0 / 100) * 100), 100)
        cogs = b3.number_input("Cost per pack ₹", 10.0, 120.0, float(w0["cogs"]), 1.0)
        pm = b4.number_input("Platform margin %", 5.0, 50.0, float(w0["platform_margin_pct"]), 1.0)
    if b["units"] <= 0 or pd.isna(b["rank"]):
        st.warning("Not enough in-stock days for this item to estimate anything.")
    else:
        sc = D.scenario(fx, lv, key, b, disc, spend, cogs, pm)
        bf, af = sc["before"], sc["after"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Search position", f"#{af['rank']:.0f}", f"{bf['rank'] - af['rank']:+.1f} places",
                  help=f"Now about #{bf['rank']:.0f}")
        m2.metric("Units a day", f"{af['units']:.0f}", f"{af['units'] - bf['units']:+.0f} vs {bf['units']:.0f} now")
        m3.metric("Sales a day", rupees(af["revenue"]), f"{af['revenue'] - bf['revenue']:+,.0f}")
        m4.metric("Profit a day (after ads)", rupees(af["profit"]), f"{af['profit'] - bf['profit']:+,.0f}")
        w1 = sc["waterfall_after"]
        wl, wr = st.columns([3, 2])
        with wl:
            st.markdown("**Where the money from one pack goes**")
            st.dataframe(pd.DataFrame({
                "": ["MRP", "Discount", "Selling price", f"Platform margin ({w1['platform_margin_pct']:.0f}%)",
                     "Cost to make", "Freight", "Profit per pack"],
                "Now": [w0["mrp"], -w0["discount"], w0["price"], -w0["platform_cut"], -w0["cogs"], -w0["logistics"],
                        w0["profit"]],
                "With your changes": [w1["mrp"], -w1["discount"], w1["price"], -w1["platform_cut"], -w1["cogs"],
                                      -w1["logistics"], w1["profit"]],
            }).round(1), hide_index=True, use_container_width=True)
        with wr:
            be = w1["break_even_roas"]
            st.markdown("**Is it worth it?**")
            lines = [f"- Ads pay for themselves only if every ₹1 of ads brings **₹{be:.1f}** of sales "
                     "(break-even ROAS)." if be != float("inf") else "- At these terms every pack loses money."]
            if sc["incremental_roas"] is not None:
                ok = "above" if sc["incremental_roas"] >= be else "below"
                lines.append(f"- The extra ads here bring about **₹{sc['incremental_roas']:.1f}** per ₹1, {ok} break-even.")
            lines.append(f"- Shelf stock lasts **{sc['shelf_days']:.1f} days** at the new rate"
                         + (" (restock before pushing)." if sc["shelf_days"] < 3 else "."))
            extra = sc["extra_units_14d"]
            if extra > 0:
                row = plan[plan["internal_code"] == key[0]].iloc[0]
                lines.append(f"- Adds about **{extra:,.0f} units** to the next 14 days. Production plan for "
                             f"{prod} today: *{row['suggestion']}*.")
            st.markdown("\n".join(lines))
    st.markdown("**Best moves this week** (two simple moves tried on every item, ranked by extra profit a day)")
    st.dataframe(public(opps), use_container_width=True, hide_index=True)
    st.caption("'Restock first' means pushing it now would just sell it out faster. Costs, platform margins and "
               "freight are assumptions until we have your real terms.")
    with st.expander("How sure is this, and how we'd check it for real"):
        try:
            import generate_data as G

            truth = pd.DataFrame({
                "effect": ["Search position (elasticity)", "Discount (per 100%)", "Diwali week", "Ads → places per log step"],
                "planted in the sample data": [G.RANK_ELASTICITY, G.DISCOUNT_COEF, 1.5, -G.AD_RANK_K],
                "the model found": [round(fx.rank_elasticity, 2), round(fx.discount_coef, 2),
                                    round(fx.festival["Diwali week"], 2), round(fx.ad_rank_k, 2)],
            })
            st.markdown("The sample data has known effects planted in it, so we can check the method finds them:")
            st.dataframe(truth, hide_index=True)
        except Exception:
            pass
        st.markdown(
            "- The model only uses days when the item was in stock, so stockouts don't look like low demand.\n"
            "- On real data, ads and discounts often run when demand is already high, which flatters them. So "
            "before a big change we run it in one city for 2 weeks and keep a similar city as the control.\n"
            "- With a few months of history the numbers come with a range, not a single figure."
        )

# ---------------- Ask ----------------
with t_ask:
    st.caption("Sample questions. In the full version you type any question in plain language; the assistant turns "
               "it into a query like the one shown, and every number in the answer comes from that query.")
    q = st.selectbox("Question", list(A.QUESTIONS))
    text, table, sql = A.QUESTIONS[q](sales, masters, lv, plan)
    st.success(text)
    st.dataframe(table, use_container_width=True, hide_index=True)
    with st.expander("The query behind this answer"):
        st.code(sql, language="sql")
