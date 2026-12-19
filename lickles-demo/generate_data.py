"""Generate synthetic quick-commerce data for the ops demo.

Everything here is made up. Fixed seed, so every run writes identical files.
Writes into data/ next to this script. See demo-spec.md section 3.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
OUT = Path(__file__).parent / "data"

# Data covers 19 Sep to 18 Dec 2026 (91 days). The first 90 days are the main
# files; 18 Dec is split out into data/day_91/ for the live upload moment.
START = pd.Timestamp("2026-09-19")
N_DAYS = 91
DAYS = pd.date_range(START, periods=N_DAYS, freq="D")
UPLOAD_DAY = DAYS[-1]  # 2026-12-18
END_STATE = UPLOAD_DAY + pd.Timedelta(days=1)  # "today" after the upload: 19 Dec

SKUS = [
    # code, product, mrp, base units/day (all platforms, all cities)
    ("LK-MK-PERI", "Peri Peri Popped Lotus Seeds", 130, 260),
    ("LK-MK-BUTG", "Butter Garlic Popped Lotus Seeds", 130, 220),
    ("LK-MK-WASA", "Wasabi Popped Lotus Seeds", 150, 120),
    ("LK-MK-TRUF", "Truffle Popped Lotus Seeds", 150, 90),
    ("LK-RC-SCHZ", "Brown Rice Chips, Schezwan", 99, 200),
    ("LK-RC-LEMS", "Brown Rice Chips, Lemon Salt", 99, 150),
    ("LK-RC-TRUF", "Brown Rice Chips, Truffle", 99, 60),
    ("LK-RC-WASA", "Brown Rice Chips, Wasabi", 99, 70),
]
PLATFORMS = {
    "Blinkit": 0.38,
    "Swiggy Instamart": 0.24,
    "Zepto": 0.22,
    "Flipkart Minutes": 0.06,
    "BB Now": 0.10,
}
CITIES = {"Bengaluru": 0.32, "Mumbai": 0.28, "Delhi NCR": 0.26, "Hyderabad": 0.14}
WEEKDAY = [0.90, 0.90, 0.90, 0.90, 1.05, 1.25, 1.20]  # Mon..Sun

PROMOS = [
    # platform, cities, sku, start, end
    ("Blinkit", list(CITIES), "LK-MK-PERI", "2026-10-10", "2026-10-16"),
    ("Swiggy Instamart", ["Mumbai", "Bengaluru"], "LK-RC-SCHZ", "2026-11-20", "2026-11-26"),
    ("Zepto", list(CITIES), "LK-MK-BUTG", "2026-12-05", "2026-12-11"),
]
PROMO_DISCOUNT = 0.15

LEAD_DAYS = 4
REORDER_COVER, ORDER_COVER, OPENING_COVER = 5, 14, 12
# Without delays the replenishment rule gives too few stockouts (spec wants
# 3-5% of series-days), so some POs arrive late. Only POs raised before day 75,
# so the last two weeks stay clean apart from the planted stories.
P_DELAY, DELAY_RANGE, DELAY_CUTOFF = 0.18, (2, 7), 75

SHELF_LIFE = 180

# ---- growth levers (the "true" effects the Grow sales model has to find) ----
RANK_ELASTICITY = -0.5   # rank 8 -> 2 doubles sales
DISCOUNT_COEF = 2.2      # 15% off -> x1.39
AD_RANK_K = 1.6          # Rs 1,000/day of ads -> about 3.8 places higher
OOS_RANK_PENALTY = 4.0   # places lost the day after the shelf goes empty
PENALTY_DECAY = 0.75
RANK_NOISE = 0.9
ORGANIC_RANK = {"LK-MK-PERI": 3, "LK-MK-BUTG": 4, "LK-MK-WASA": 7, "LK-MK-TRUF": 8,
                "LK-RC-SCHZ": 4, "LK-RC-LEMS": 6, "LK-RC-TRUF": 11, "LK-RC-WASA": 10}
RANK_OFFSET = {"Blinkit": 0, "Swiggy Instamart": 1, "Zepto": 1, "Flipkart Minutes": 2, "BB Now": 2}
AD_PROB = {"Blinkit": 0.45, "Swiggy Instamart": 0.35, "Zepto": 0.35, "Flipkart Minutes": 0.1, "BB Now": 0.1}
AD_LEVELS = [300, 500, 800, 1200, 1500]

# Assumptions for the profit maths (all to confirm with the client).
COGS = {"LK-MK-PERI": 48, "LK-MK-BUTG": 48, "LK-MK-WASA": 55, "LK-MK-TRUF": 58,
        "LK-RC-SCHZ": 30, "LK-RC-LEMS": 30, "LK-RC-TRUF": 34, "LK-RC-WASA": 32}
LOGISTICS_PER_UNIT = 6  # freight to platform warehouses, per pack
PLATFORM_MARGIN = {"Blinkit": 28, "Swiggy Instamart": 25, "Zepto": 27, "Flipkart Minutes": 22, "BB Now": 24}


def festival(d: pd.Timestamp) -> float:
    if pd.Timestamp("2026-10-31") <= d <= pd.Timestamp("2026-11-08"):
        return 1.5
    if pd.Timestamp("2026-11-09") <= d <= pd.Timestamp("2026-11-13"):
        return 0.85
    return 1.0


def trend(code: str, i: int) -> float:
    # Butter Garlic grows 0.5% a day over the last 30 days.
    if code == "LK-MK-BUTG" and i >= N_DAYS - 30:
        return 1.005 ** (i - (N_DAYS - 30) + 1)
    return 1.0


def promo_on(platform: str, city: str, code: str, d: pd.Timestamp) -> bool:
    return any(
        p == platform and city in cs and c == code and pd.Timestamp(s) <= d <= pd.Timestamp(e)
        for p, cs, c, s, e in PROMOS
    )


def day_idx(date: str) -> int:
    return int((pd.Timestamp(date) - START).days)


def sku_codes() -> pd.DataFrame:
    rows = []
    for n, (code, name, mrp, _) in enumerate(SKUS):
        flavour = code.split("-")[-1]
        rows.append(
            {
                "internal_code": code,
                "product_name": name,
                "mrp": mrp,
                "blinkit_id": str(51200 + 37 * n),
                "instamart_code": f"IM{884300 + 11 * n}",
                "zepto_id": f"zp_{(0x7F3A91 + 4099 * n):06x}",
                "flipkart_fsn": f"SNKG{'MK' if '-MK-' in code else 'RC'}{flavour}40{n:02d}ZX",
                "bb_sku": str(40312000 + 17 * n),
            }
        )
    return pd.DataFrame(rows)


def _windows(rng, n_windows, length, prob):
    """Random on/off windows over the history (used for ads and discounts)."""
    on = np.zeros(N_DAYS, dtype=bool)
    for _ in range(n_windows):
        if rng.random() < prob:
            ln = int(rng.integers(*length))
            st = int(rng.integers(0, N_DAYS - ln - 7))  # keep the last week clean
            on[st:st + ln] = True
    return on


def simulate(rng: np.random.Generator):
    """Day-by-day simulation for every SKU x platform x city.

    Demand depends on weekday, festival, trend, discount and search rank.
    Rank depends on the product's organic position, ad spend, and a penalty
    after the shelf goes empty (an out-of-stock product drops out of search).
    """
    peri_key = ("LK-MK-PERI", "Blinkit", "Bengaluru")
    i_cut, i_out = day_idx("2026-12-09"), day_idx("2026-12-15")
    i_ads = day_idx("2026-12-12")

    rows, pos = [], []
    po_seq = {p: 1000 for p in PLATFORMS}
    for code, _, mrp, base in SKUS:
        keyword = "makhana" if "-MK-" in code else "rice chips"
        for plat, ps in PLATFORMS.items():
            for city, cs in CITIES.items():
                base_rate = base * ps * cs
                organic = ORGANIC_RANK[code] + RANK_OFFSET[plat] + int(rng.integers(-1, 2))
                noise = rng.normal(0, RANK_NOISE, N_DAYS)
                spend_level = int(rng.choice(AD_LEVELS))
                ads_on = _windows(rng, 3, (7, 15), AD_PROB[plat])
                disc_level = float(rng.choice([0.10, 0.20]))
                disc_on = _windows(rng, 2, (5, 11), 0.35)

                stock = round(OPENING_COVER * base_rate)
                pipeline: list[dict] = []
                planted = (code, plat, city) == peri_key
                ar, penalty, was_out = 0.0, 0.0, False
                for i, d in enumerate(DAYS):
                    for po in [p for p in pipeline if p["arrive"] == i]:
                        stock += po["qty"]
                        pipeline.remove(po)

                    discount = PROMO_DISCOUNT if promo_on(plat, city, code, d) else (disc_level if disc_on[i] else 0.0)
                    spend = spend_level if ads_on[i] else 0
                    if planted and i >= i_ads:
                        spend = 800  # planted: ads keep running while the shelf is empty
                    ar = 0.85 * ar + noise[i]
                    penalty = penalty * PENALTY_DECAY + (OOS_RANK_PENALTY if was_out else 0.0)
                    rank_f = organic + ar + penalty - AD_RANK_K * np.log1p(spend / 100)
                    rank = int(np.clip(round(rank_f), 1, 30))

                    expected = (
                        base_rate * WEEKDAY[d.weekday()] * festival(d) * trend(code, i)
                        * np.exp(DISCOUNT_COEF * discount) * (rank / organic) ** RANK_ELASTICITY
                    )
                    demand = int(rng.poisson(expected))

                    if planted and i == i_cut:
                        # Planted story 1: stock lasts to 15 Dec, then nothing. The PO that
                        # would fix it (BLK-2291) is never dispatched.
                        for po in pipeline:
                            po["cancelled"] = True
                        pipeline = []
                        stock = round(6.5 * base_rate)
                    if planted and i_cut <= i < i_out and stock < demand:
                        stock = demand + int(rng.integers(3, 9))
                    if planted and i == i_out:
                        stock = max(demand // 2, 1)

                    opening = stock
                    sold = int(min(demand, stock))
                    stock -= sold
                    was_out = opening == 0
                    rows.append(
                        {
                            "date": d,
                            "internal_code": code,
                            "platform": plat,
                            "city": city,
                            "units": sold,
                            "sales_value": round(sold * mrp * (1 - discount), 2),
                            "closing_stock": int(stock),
                            "true_demand": demand,
                            "keyword": keyword,
                            # An empty shelf isn't listed in search, so the tracker shows no rank.
                            "rank": np.nan if opening == 0 else rank,
                            "discount_pct": round(discount * 100),
                            "ad_spend": spend,
                        }
                    )
                    plan_rate = base_rate * trend(code, i)
                    reorder_ok = not (planted and i >= i_cut)
                    if reorder_ok and not pipeline and stock < REORDER_COVER * plan_rate and i < N_DAYS - 1:
                        delay = 0
                        if i < DELAY_CUTOFF and rng.random() < P_DELAY:
                            delay = int(rng.integers(*DELAY_RANGE))
                        po_seq[plat] += 1
                        po = {
                            "po_id": f"{PREFIX[plat]}-{po_seq[plat]}",
                            "platform": plat,
                            "city": city,
                            "internal_code": code,
                            "qty": round(ORDER_COVER * plan_rate),
                            "po_day": i,
                            "nominal": i + LEAD_DAYS,
                            "arrive": i + LEAD_DAYS + delay,
                        }
                        pipeline.append(po)
                        pos.append(po)
    return pd.DataFrame(rows), pos


PREFIX = {"Blinkit": "BLK", "Swiggy Instamart": "IM", "Zepto": "ZPT", "Flipkart Minutes": "FKM", "BB Now": "BBN"}


def purchase_orders(pos: list[dict]) -> pd.DataFrame:
    """Open POs plus POs delivered in the last week, plus the two planted ones."""
    last = N_DAYS - 1
    out = []
    for po in pos:
        if po.get("cancelled"):
            continue
        delivered = po["arrive"] <= last
        if delivered and po["arrive"] < last - 6:
            continue
        expected = DAYS[0] + pd.Timedelta(days=po["nominal"] if delivered else po["arrive"])
        if delivered:
            status = "Delivered"
        elif po["arrive"] - last <= 2:
            status = "Dispatched"
        else:
            status = "Appointment booked"
        out.append(
            {
                "po_id": po["po_id"],
                "platform": po["platform"],
                "city": po["city"],
                "internal_code": po["internal_code"],
                "qty": po["qty"],
                "po_date": DAYS[0] + pd.Timedelta(days=po["po_day"]),
                "expected_delivery": expected,
                "po_expiry": expected + pd.Timedelta(days=7),
                "status": status,
                "invoice_no": f"INV-{po['po_id']}" if status in ("Delivered", "Dispatched") else "",
            }
        )
    out += [
        # Planted story 1: the PO that would have fixed the Peri Peri stockout.
        {
            "po_id": "BLK-2291", "platform": "Blinkit", "city": "Bengaluru",
            "internal_code": "LK-MK-PERI", "qty": 440,
            "po_date": pd.Timestamp("2026-12-09"), "expected_delivery": pd.Timestamp("2026-12-15"),
            "po_expiry": pd.Timestamp("2026-12-22"), "status": "Not dispatched", "invoice_no": "",
        },
        # Planted story 3: PO about to expire with no appointment.
        {
            "po_id": "IM-2307", "platform": "Swiggy Instamart", "city": "Mumbai",
            "internal_code": "LK-RC-SCHZ", "qty": 480,
            "po_date": pd.Timestamp("2026-12-12"), "expected_delivery": pd.Timestamp("2026-12-19"),
            "po_expiry": pd.Timestamp("2026-12-21"), "status": "Appointment not booked", "invoice_no": "",
        },
    ]
    df = pd.DataFrame(out).sort_values(["po_date", "po_id"]).reset_index(drop=True)
    for c in ("po_date", "expected_delivery", "po_expiry"):
        df[c] = df[c].dt.strftime("%Y-%m-%d")
    return df


def warehouse_stock() -> pd.DataFrame:
    # (code, batch_id, mfg_date, qty). Expiry = mfg + 180 days.
    batches = [
        ("LK-MK-PERI", "B-1142", "2026-11-20", 900),
        ("LK-MK-PERI", "B-1188", "2026-12-05", 500),
        ("LK-MK-BUTG", "B-1179", "2026-12-01", 300),
        ("LK-MK-WASA", "B-1121", "2026-11-12", 800),
        ("LK-MK-WASA", "B-1190", "2026-12-07", 600),
        ("LK-MK-TRUF", "B-1155", "2026-11-26", 1100),
        ("LK-RC-SCHZ", "B-1131", "2026-11-16", 1000),
        ("LK-RC-SCHZ", "B-1184", "2026-12-03", 1000),
        ("LK-RC-LEMS", "B-1160", "2026-11-28", 1800),
        # Planted story 2: 24 days of shelf life left on 19 Dec.
        ("LK-RC-TRUF", "B-0917", "2026-07-16", 600),
        ("LK-RC-TRUF", "B-1171", "2026-11-30", 400),
        # Planted story 5: far too much Wasabi chips.
        ("LK-RC-WASA", "B-1102", "2026-11-04", 1500),
        ("LK-RC-WASA", "B-1137", "2026-11-18", 1200),
        ("LK-RC-WASA", "B-1166", "2026-11-29", 900),
    ]
    df = pd.DataFrame(batches, columns=["internal_code", "batch_id", "mfg_date", "qty"])
    mfg = pd.to_datetime(df["mfg_date"])
    df["expiry_date"] = (mfg + pd.Timedelta(days=SHELF_LIFE)).dt.strftime("%Y-%m-%d")
    return df[["internal_code", "batch_id", "mfg_date", "expiry_date", "qty"]]


def production_params() -> pd.DataFrame:
    rows = []
    for code, *_ in SKUS:
        mk = "-MK-" in code
        in_prod, ready = 0, ""
        if code == "LK-RC-SCHZ":
            in_prod, ready = 2000, "2026-12-22"
        if code == "LK-MK-TRUF":
            in_prod, ready = 1500, "2026-12-21"
        rows.append(
            {
                "internal_code": code,
                "batch_size": 1500 if mk else 2000,
                "lead_time_days": 5,
                "shelf_life_days": SHELF_LIFE,
                "in_production_qty": in_prod,
                "in_production_ready_date": ready,
            }
        )
    return pd.DataFrame(rows)


def promotions() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"platform": p, "cities": "; ".join(cs), "internal_code": c, "start": s, "end": e,
             "discount_pct": int(PROMO_DISCOUNT * 100)}
            for p, cs, c, s, e in PROMOS
        ]
    )


# ---------- portal layouts (deliberately different, like the real portals) ----------

def _join(sales: pd.DataFrame, codes: pd.DataFrame, platform: str) -> pd.DataFrame:
    df = sales[sales["platform"] == platform].merge(codes, on="internal_code")
    return df.sort_values(["date", "internal_code", "city"], kind="stable").reset_index(drop=True)


def write_blinkit(df, path):
    out = pd.DataFrame(
        {
            "date": df["date"].dt.strftime("%Y-%m-%d"),
            "item_id": df["blinkit_id"],
            "item_name": df["product_name"] + " 40g",
            "city": df["city"],
            "qty_sold": df["units"],
            "mrp": df["mrp"],
            "gmv": df["sales_value"],
            "inventory_at_end_of_day": df["closing_stock"],
        }
    )
    out.to_csv(path, index=False)


def write_instamart(df, path):
    out = pd.DataFrame(
        {
            "Date": df["date"].dt.strftime("%d-%b"),  # no year, a real Instamart quirk
            "SKU Code": df["instamart_code"],
            "Product": "Lotus/Rice Snack - " + df["product_name"],
            "City": df["city"].replace({"Bengaluru": "Bangalore"}),
            "Units": df["units"],
            "Sales Value": df["sales_value"],
            "Closing Stock": df["closing_stock"],
        }
    )
    out.to_csv(path, index=False)


def write_zepto(df, path):
    out = pd.DataFrame(
        {
            "order_date": df["date"].dt.strftime("%d/%m/%Y"),
            "sku_id": df["zepto_id"],
            "sku_title": df["product_name"] + " (40 g)",
            "city_name": df["city"].replace({"Delhi NCR": "Gurgaon"}),
            "units_sold": df["units"],
            "net_sales": df["sales_value"],
            "soh": df["closing_stock"],
        }
    )
    out.to_csv(path, index=False)


def write_flipkart(df, path):
    out = pd.DataFrame(
        {
            "Day": df["date"].dt.strftime("%d %b %Y"),
            "FSN": df["flipkart_fsn"],
            "Title": df["product_name"],
            "Location": df["city"],
            "Qty": df["units"],
            "Revenue": df["sales_value"],
            "Stock": df["closing_stock"],
        }
    )
    junk = (
        "Flipkart Minutes - Seller Sales & Inventory Report,,,,,,\n"
        f"Generated on: {(UPLOAD_DAY + pd.Timedelta(days=1)).strftime('%d-%m-%Y')} 06:00,,,,,,\n"
        ",,,,,,\n"
    )
    path.write_text(junk + out.to_csv(index=False))


def write_bbnow(df, path):
    out = pd.DataFrame(
        {
            "report_date": df["date"].dt.strftime("%d-%m-%Y"),
            "bb_sku": df["bb_sku"],
            "description": df["product_name"].str.upper(),
            "city": df["city"],
            "sale_qty": df["units"],
            "sale_amount": df["sales_value"],
            "stock_qty": df["closing_stock"],
        }
    )
    # A few blank rows, like a hand-touched export.
    lines = out.to_csv(index=False).splitlines()
    body = [lines[0]]
    for n, line in enumerate(lines[1:], 1):
        body.append(line)
        if n % 97 == 0:
            body.append(",,,,,,")
    path.write_text("\n".join(body) + "\n")


WRITERS = {
    "Blinkit": ("blinkit_sales.csv", write_blinkit),
    "Swiggy Instamart": ("instamart_sales.csv", write_instamart),
    "Zepto": ("zepto_sales.csv", write_zepto),
    "Flipkart Minutes": ("flipkart_minutes_sales.csv", write_flipkart),
    "BB Now": ("bbnow_sales.csv", write_bbnow),
}


def main(out: Path = OUT) -> None:
    rng = np.random.default_rng(SEED)
    sales, pos = simulate(rng)
    codes = sku_codes()

    out.mkdir(parents=True, exist_ok=True)
    (out / "day_91").mkdir(exist_ok=True)
    main_part = sales[sales["date"] < UPLOAD_DAY]
    last_part = sales[sales["date"] == UPLOAD_DAY]
    for plat, (fname, writer) in WRITERS.items():
        writer(_join(main_part, codes, plat), out / fname)
        writer(_join(last_part, codes, plat), out / "day_91" / fname)

    codes.to_csv(out / "sku_map.csv", index=False)
    warehouse_stock().to_csv(out / "warehouse_stock.csv", index=False)
    purchase_orders(pos).to_csv(out / "purchase_orders.csv", index=False)
    production_params().to_csv(out / "production_params.csv", index=False)
    promotions().to_csv(out / "promotions.csv", index=False)

    # Growth levers. Search rank as a rank tracker would report it (blank = not listed),
    # discounts and ad spend as the brand's own pricing and ads sheets would have them.
    levers = sales.assign(date=sales["date"].dt.strftime("%Y-%m-%d"))
    levers[["date", "platform", "city", "internal_code", "keyword", "rank"]].to_csv(
        out / "search_rank.csv", index=False)
    levers[["date", "platform", "city", "internal_code", "discount_pct", "ad_spend"]].to_csv(
        out / "ads_and_discounts.csv", index=False)
    pd.DataFrame({"internal_code": list(COGS), "cogs_per_unit": list(COGS.values()),
                  "logistics_per_unit": LOGISTICS_PER_UNIT}).merge(
        codes[["internal_code", "mrp"]], on="internal_code").to_csv(out / "unit_economics.csv", index=False)
    pd.DataFrame({"platform": list(PLATFORM_MARGIN), "platform_margin_pct": list(PLATFORM_MARGIN.values())}).to_csv(
        out / "platform_terms.csv", index=False)

    # What the mock portals serve: the full history in one canonical table.
    backend = sales[["date", "internal_code", "platform", "city", "units", "sales_value", "closing_stock"]].copy()
    backend["date"] = backend["date"].dt.strftime("%Y-%m-%d")
    backend.to_csv(out / "_portal_backend.csv", index=False)

    truth = sales[["date", "internal_code", "platform", "city", "units", "true_demand"]].copy()
    truth["date"] = truth["date"].dt.strftime("%Y-%m-%d")
    truth.to_csv(out / "_truth.csv", index=False)  # for checking only; the app never reads it

    lost = (sales["true_demand"] - sales["units"]).clip(lower=0)
    zero_open = ((sales["units"] == 0) & (sales["closing_stock"] == 0)).mean()
    sold_out = (sales["closing_stock"] == 0).mean()
    print(f"Wrote {out}: {len(main_part)} main rows + {len(last_part)} day-91 rows")
    print(f"Fully-out days {zero_open:.1%}, sold-out days {sold_out:.1%}, units lost to stockouts {int(lost.sum())}")
    print(f"Rank: median {sales['rank'].median():.0f}, range {sales['rank'].min():.0f}-{sales['rank'].max():.0f}; "
          f"ad days {(sales['ad_spend'] > 0).mean():.1%}; discount days {(sales['discount_pct'] > 0).mean():.1%}")


if __name__ == "__main__":
    main()
