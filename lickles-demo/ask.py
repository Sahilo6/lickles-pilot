"""Sample questions, each answered by running a query on the data.

Every answer is built from the result of the SQL shown under it: the query runs
in DuckDB on the same tables the rest of the app uses, and the sentence is filled
in from its result. test_logic.py checks each query against a separate pandas
calculation.

In the full version an LLM turns a typed question into a query like these and
writes the sentence around the result; every number still comes from the query.
Here the questions are fixed, so there is no LLM and nothing to go wrong.
"""
from __future__ import annotations

import pandas as pd

import logic as L


def run(sql: str, **tables: pd.DataFrame) -> pd.DataFrame:
    """Run one query on in-memory tables. Imported here so a missing DuckDB
    only affects the question box, never the rest of the demo."""
    import duckdb

    con = duckdb.connect()
    try:
        for name, df in tables.items():
            con.register(name, df)
        out = con.execute(sql).df()
    finally:
        con.close()
    # SUM and COUNT come back as floats or 128-bit ints; show whole numbers as whole numbers.
    for col in out.columns:
        s = out[col]
        if pd.api.types.is_numeric_dtype(s) and s.notna().all() and (s == s.round()).all():
            out[col] = s.astype("int64")
    return out


def _sql(template: str, sales: pd.DataFrame) -> str:
    """Put the latest day in the data into the query. 'Last 7 days' means that day and
    the six before it, the same window the screens use."""
    last = sales["date"].max()
    return template.replace("{last}", f"DATE '{last:%Y-%m-%d}'")


def top_products(sales, m, lv, plan):
    sql = _sql("""SELECT product, SUM(units) AS units, ROUND(SUM(sales_value)) AS sales_value
FROM daily_sales
WHERE date > {last} - 7
GROUP BY product
ORDER BY units DESC, product;""", sales)
    d = run(sql, daily_sales=sales)
    top, low = d.iloc[0], d.iloc[-1]
    text = (f"{top['product']} sold the most in the last 7 days: {int(top['units']):,} units, "
            f"₹{top['sales_value'] / 1e5:.2f} lakh. The slowest was {low['product']} ({int(low['units']):,}).")
    return text, d, sql


def stockout_cities(sales, m, lv, plan):
    sql = _sql("""-- a stockout day: nothing sold and nothing left on the shelf
SELECT city,
  COUNT(*) FILTER (WHERE units = 0 AND closing_stock <= 0) AS days_out,
  COUNT(DISTINCT internal_code) AS items
FROM daily_sales
WHERE date > {last} - 30
GROUP BY city
ORDER BY days_out DESC, city;""", sales)
    d = run(sql, daily_sales=sales)
    top = d.iloc[0]
    text = f"{top['city']} had the most stockout days in the last 30 days: {int(top['days_out'])} item-days with an empty shelf."
    return text, d, sql


def platform_growth(sales, m, lv, plan):
    sql = _sql("""WITH t AS (
  SELECT platform,
    SUM(units) FILTER (WHERE date > {last} - 14) AS last_14,
    SUM(units) FILTER (WHERE date <= {last} - 14 AND date > {last} - 28) AS prior_14
  FROM daily_sales
  GROUP BY platform
)
SELECT platform, last_14 AS "last 14 days", prior_14 AS "14 days before",
  ROUND(100 * (CAST(last_14 AS DOUBLE) / prior_14 - 1), 1) AS "change %"
FROM t
ORDER BY CAST(last_14 AS DOUBLE) / prior_14 DESC;""", sales)
    d = run(sql, daily_sales=sales)
    top = d.iloc[0]
    text = f"{top['platform']} grew fastest: {top['change %']:+.1f}% in the last two weeks against the two weeks before."
    return text, d, sql


def what_to_make(sales, m, lv, plan):
    sql = """-- production_plan is rebuilt every morning from the 14-day demand estimate
SELECT product, suggestion, why
FROM production_plan
WHERE suggestion LIKE 'Make%' OR suggestion LIKE 'Do not%';"""
    d = run(sql, production_plan=plan[[c for c in plan.columns if not c.startswith("_")]])
    makes = d[d["suggestion"].str.startswith("Make")]
    text = (f"Make {len(makes)} product(s) in the next two weeks: " + "; ".join(
        f"{r.product}, {r.suggestion[5:].replace(' (', ' = ').replace(' units)', ' units')}"
        for r in makes.itertuples()) + ".") if len(makes) else \
        "Nothing needs a new batch in the next two weeks."
    return text, d, sql


def ads_on_empty_shelf(sales, m, lv, plan):
    sql = _sql("""SELECT s.product, s.platform, s.city, COUNT(DISTINCT date) AS days, SUM(a.ad_spend) AS wasted
FROM daily_sales s
JOIN ads_and_discounts a USING (date, platform, city, internal_code)
WHERE s.units = 0 AND s.closing_stock <= 0 AND a.ad_spend > 0
  AND date > {last} - 7
GROUP BY 1, 2, 3
ORDER BY wasted DESC;""", sales)
    d = run(sql, daily_sales=sales, ads_and_discounts=lv.ads)
    text = (f"₹{d['wasted'].sum():,.0f} of ads in the last 7 days ran while the product was out of stock, "
            f"mostly {d.iloc[0]['product']} on {d.iloc[0]['platform']}, {d.iloc[0]['city']}.") if len(d) else \
        "No ads ran on an empty shelf in the last 7 days."
    return text, d, sql


def rank_slipping(sales, m, lv, plan):
    sql = _sql("""WITH w AS (
  SELECT internal_code, platform, city,
    AVG(rank) FILTER (WHERE date <= {last} - 7 AND date > {last} - 14) AS last_week,
    AVG(rank) FILTER (WHERE date > {last} - 7 AND date <= {last}) AS this_week
  FROM search_rank
  WHERE rank IS NOT NULL
  GROUP BY 1, 2, 3
)
SELECT k.product_name AS product, w.platform, w.city,
  ROUND(last_week, 1) AS "position last week",
  ROUND(this_week, 1) AS "position this week",
  ROUND(this_week - last_week, 1) AS "places lost"
FROM w JOIN sku_map k USING (internal_code)
WHERE last_week IS NOT NULL AND this_week IS NOT NULL
ORDER BY "places lost" DESC, product, platform, city
LIMIT 5;""", sales)
    d = run(sql, search_rank=lv.ranks, sku_map=m.sku_map)
    top = d.iloc[0]
    text = (f"The biggest slip: {top['product']} on {top['platform']}, {top['city']}, from about "
            f"#{top['position last week']:.0f} to #{top['position this week']:.0f}.")
    return text, d, sql


QUESTIONS = {
    "Which products sold the most in the last 7 days?": top_products,
    "Which city had the most stockouts in the last 30 days?": stockout_cities,
    "Which platform is growing fastest?": platform_growth,
    "What should we make in the next two weeks?": what_to_make,
    "Are we paying for ads on products that are out of stock?": ads_on_empty_shelf,
    "Where did our search position slip the most this week?": rank_slipping,
}
