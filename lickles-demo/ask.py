"""Sample questions, each answered by a query on the data.

In the full version an LLM turns a typed question into a query like these and
writes the sentence around the result; every number still comes from the query.
Here the questions are fixed, so there is no LLM and nothing to go wrong.
"""
from __future__ import annotations

import pandas as pd

import logic as L


def _last(sales, days):
    end = sales["date"].max()
    return sales[sales["date"] > end - pd.Timedelta(days=days)]


def top_products(sales, m, lv, plan):
    d = _last(sales, 7).groupby("product").agg(units=("units", "sum"), sales_value=("sales_value", "sum"))
    d = d.sort_values("units", ascending=False).reset_index()
    d["sales_value"] = d["sales_value"].round()
    top = d.iloc[0]
    text = (f"{top['product']} sold the most in the last 7 days: {int(top['units']):,} units, "
            f"₹{top['sales_value'] / 1e5:.2f} lakh. The slowest was {d.iloc[-1]['product']} ({int(d.iloc[-1]['units']):,}).")
    sql = """SELECT product, SUM(units) AS units, SUM(sales_value) AS sales_value
FROM daily_sales WHERE date > CURRENT_DATE - 7
GROUP BY product ORDER BY units DESC;"""
    return text, d, sql


def stockout_cities(sales, m, lv, plan):
    f = L.with_flags(_last(sales, 30))
    d = f.groupby("city").agg(days_out=("fully_out", "sum"), items=("internal_code", "nunique")).reset_index()
    d = d.sort_values("days_out", ascending=False)
    top = d.iloc[0]
    text = f"{top['city']} had the most stockout days in the last 30 days: {int(top['days_out'])} item-days with an empty shelf."
    sql = """SELECT city, COUNT(*) FILTER (WHERE units = 0 AND closing_stock = 0) AS days_out
FROM daily_sales WHERE date > CURRENT_DATE - 30
GROUP BY city ORDER BY days_out DESC;"""
    return text, d, sql


def platform_growth(sales, m, lv, plan):
    end = sales["date"].max()
    recent = sales[sales["date"] > end - pd.Timedelta(days=14)].groupby("platform")["units"].sum()
    prior = sales[(sales["date"] <= end - pd.Timedelta(days=14)) & (sales["date"] > end - pd.Timedelta(days=28))]
    prior = prior.groupby("platform")["units"].sum()
    d = pd.DataFrame({"last 14 days": recent, "14 days before": prior})
    d["change %"] = (100 * (d["last 14 days"] / d["14 days before"] - 1)).round(1)
    d = d.sort_values("change %", ascending=False).reset_index()
    top = d.iloc[0]
    text = f"{top['platform']} grew fastest: {top['change %']:+.1f}% in the last two weeks against the two weeks before."
    sql = """SELECT platform,
  SUM(units) FILTER (WHERE date > CURRENT_DATE - 14) AS last_14,
  SUM(units) FILTER (WHERE date <= CURRENT_DATE - 14 AND date > CURRENT_DATE - 28) AS prior_14
FROM daily_sales GROUP BY platform ORDER BY last_14 / prior_14 DESC;"""
    return text, d, sql


def what_to_make(sales, m, lv, plan):
    d = plan[plan["suggestion"].str.startswith(("Make", "Do not"))][["product", "suggestion", "why"]]
    makes = d[d["suggestion"].str.startswith("Make")]
    text = (f"Make {len(makes)} product(s) in the next two weeks: " + "; ".join(
        f"{r.product}, {r.suggestion[5:].replace(' (', ' = ').replace(' units)', ' units')}"
        for r in makes.itertuples()) + ".") if len(makes) else \
        "Nothing needs a new batch in the next two weeks."
    sql = """-- production_plan is rebuilt every morning from the 14-day demand estimate
SELECT product, suggestion, why FROM production_plan
WHERE suggestion LIKE 'Make%' OR suggestion LIKE 'Do not%';"""
    return text, d.reset_index(drop=True), sql


def ads_on_empty_shelf(sales, m, lv, plan):
    last = sales["date"].max()
    f = L.with_flags(sales[sales["date"] > last - pd.Timedelta(days=7)])
    d = f.merge(lv.ads, on=["date"] + L.SERIES)
    d = d[d["fully_out"] & (d["ad_spend"] > 0)]
    d = d.groupby(["product", "platform", "city"]).agg(days=("date", "nunique"), wasted=("ad_spend", "sum"))
    d = d.sort_values("wasted", ascending=False).reset_index()
    text = (f"₹{d['wasted'].sum():,.0f} of ads in the last 7 days ran while the product was out of stock, "
            f"mostly {d.iloc[0]['product']} on {d.iloc[0]['platform']}, {d.iloc[0]['city']}.") if len(d) else \
        "No ads ran on an empty shelf in the last 7 days."
    sql = """SELECT s.product, s.platform, s.city, COUNT(*) AS days, SUM(a.ad_spend) AS wasted
FROM daily_sales s JOIN ads_and_discounts a USING (date, platform, city, internal_code)
WHERE s.units = 0 AND s.closing_stock = 0 AND a.ad_spend > 0 AND s.date > CURRENT_DATE - 7
GROUP BY 1, 2, 3 ORDER BY wasted DESC;"""
    return text, d, sql


def rank_slipping(sales, m, lv, plan):
    last = sales["date"].max()
    r = lv.ranks[lv.ranks["date"] <= last].dropna(subset=["rank"])
    a = r[r["date"] > last - pd.Timedelta(days=7)].groupby(L.SERIES)["rank"].mean()
    b = r[(r["date"] <= last - pd.Timedelta(days=7)) & (r["date"] > last - pd.Timedelta(days=14))].groupby(L.SERIES)["rank"].mean()
    d = pd.DataFrame({"position last week": b, "position this week": a}).dropna()
    d["places lost"] = (d["position this week"] - d["position last week"]).round(1)
    d = d.sort_values("places lost", ascending=False).head(5).reset_index()
    d["product"] = d["internal_code"].map(L.name_of(m))
    d = d[["product", "platform", "city", "position last week", "position this week", "places lost"]].round(1)
    top = d.iloc[0]
    text = (f"The biggest slip: {top['product']} on {top['platform']}, {top['city']}, from about "
            f"#{top['position last week']:.0f} to #{top['position this week']:.0f}.")
    sql = """SELECT internal_code, platform, city,
  AVG(rank) FILTER (WHERE date > CURRENT_DATE - 7) - AVG(rank) FILTER (WHERE date <= CURRENT_DATE - 7
     AND date > CURRENT_DATE - 14) AS places_lost
FROM search_rank GROUP BY 1, 2, 3 ORDER BY places_lost DESC LIMIT 5;"""
    return text, d, sql


QUESTIONS = {
    "Which products sold the most in the last 7 days?": top_products,
    "Which city had the most stockouts in the last 30 days?": stockout_cities,
    "Which platform is growing fastest?": platform_growth,
    "What should we make in the next two weeks?": what_to_make,
    "Are we paying for ads on products that are out of stock?": ads_on_empty_shelf,
    "Where did our search position slip the most this week?": rank_slipping,
}
