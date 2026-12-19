"""What moves sales: search rank, discounts, ads, festivals. And what-ifs.

Pure functions, no Streamlit, no LLM. The model is a Poisson regression on
daily units with one baseline per product x platform x city, fitted on
in-stock days only (sold-out days understate demand). Ads are modelled as
buying search rank, which is how they work on quick-commerce apps.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import logic as L

SERIES = L.SERIES
FESTIVALS = [  # (name, start, end); extend with the client's real calendar
    ("Diwali week", "2026-10-31", "2026-11-08"),
    ("Week after Diwali", "2026-11-09", "2026-11-13"),
]
RANK_BUCKETS = [(1, 2, "#1-2"), (3, 4, "#3-4"), (5, 7, "#5-7"), (8, 10, "#8-10"), (11, 99, "#11+")]


@dataclass
class Levers:
    ranks: pd.DataFrame      # date, platform, city, internal_code, keyword, rank
    ads: pd.DataFrame        # date, platform, city, internal_code, discount_pct, ad_spend
    unit_econ: pd.DataFrame  # internal_code, cogs_per_unit, mrp
    terms: pd.DataFrame      # platform, platform_margin_pct


@dataclass
class Effects:
    rank_elasticity: float   # % change in units per % change in rank position
    discount_coef: float     # log-units per unit of discount fraction
    festival: dict           # name -> multiplier
    ad_rank_k: float         # change in rank per unit of log1p(spend/100)
    n_days: int              # in-stock days the fit used


def load_levers(folder: Path) -> Levers:
    folder = Path(folder)
    return Levers(
        pd.read_csv(folder / "search_rank.csv", parse_dates=["date"]),
        pd.read_csv(folder / "ads_and_discounts.csv", parse_dates=["date"]),
        pd.read_csv(folder / "unit_economics.csv"),
        pd.read_csv(folder / "platform_terms.csv"),
    )


def panel(sales: pd.DataFrame, lv: Levers) -> pd.DataFrame:
    df = L.with_flags(sales).merge(lv.ranks, on=["date"] + SERIES, how="left")
    df = df.merge(lv.ads, on=["date"] + SERIES, how="left")
    df["discount_pct"] = df["discount_pct"].fillna(0)
    df["ad_spend"] = df["ad_spend"].fillna(0)
    return df


def _fest_cols(dates: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({name: dates.between(pd.Timestamp(a), pd.Timestamp(b)).astype(float)
                         for name, a, b in FESTIVALS}, index=dates.index)


def fit(sales: pd.DataFrame, lv: Levers, iters: int = 30) -> Effects:
    df = panel(sales, lv)
    df = df[~df["sold_out"] & df["rank"].notna()].copy()
    y = df["units"].to_numpy(float)

    cols = {"log_rank": np.log(df["rank"].to_numpy(float)), "discount": df["discount_pct"].to_numpy(float) / 100}
    fest = _fest_cols(df["date"])
    for c in fest:
        cols[c] = fest[c].to_numpy()
    wd = df["date"].dt.weekday.to_numpy()
    for k in range(1, 7):
        cols[f"wd{k}"] = (wd == k).astype(float)
    t = (df["date"] - df["date"].min()).dt.days.to_numpy(float) / 90
    for code in sorted(df["internal_code"].unique()):  # a slow trend per product
        cols[f"trend_{code}"] = t * (df["internal_code"] == code).to_numpy(float)
    names = list(cols)
    sid = df.groupby(SERIES, sort=True).ngroup().to_numpy()
    fe = np.zeros((len(df), sid.max() + 1))
    fe[np.arange(len(df)), sid] = 1.0
    X = np.column_stack([np.column_stack([cols[n] for n in names]), fe])

    # Poisson regression by iteratively reweighted least squares.
    eta = np.log(y + 0.5)
    for _ in range(iters):
        mu = np.exp(eta)
        z = eta + (y - mu) / mu
        w = np.sqrt(mu)
        beta, *_ = np.linalg.lstsq(X * w[:, None], z * w, rcond=None)
        new_eta = X @ beta
        if np.max(np.abs(new_eta - eta)) < 1e-7:
            eta = new_eta
            break
        eta = new_eta
    b = dict(zip(names, beta[: len(names)]))

    # Ads -> rank: rank = series level + k * log1p(spend/100), within each series.
    r = df.assign(x=np.log1p(df["ad_spend"] / 100))
    g = r.groupby(SERIES)
    xd = r["x"] - g["x"].transform("mean")
    yd = r["rank"] - g["rank"].transform("mean")
    k = float((xd * yd).sum() / (xd ** 2).sum())

    return Effects(
        rank_elasticity=float(b["log_rank"]),
        discount_coef=float(b["discount"]),
        festival={name: float(np.exp(b[name])) for name, *_ in FESTIVALS},
        ad_rank_k=k,
        n_days=len(df),
    )


def rank_curve(sales: pd.DataFrame, lv: Levers) -> pd.DataFrame:
    """Sales by search position, as an index: 100 = that item's normal day."""
    df = panel(sales, lv)
    df = df[~df["sold_out"] & df["rank"].notna()].copy()
    df["index"] = 100 * df["units"] / df.groupby(SERIES)["units"].transform("mean")
    rows = []
    for lo, hi, label in RANK_BUCKETS:
        part = df[df["rank"].between(lo, hi)]
        rows.append({"search position": label, "sales index": round(part["index"].mean()), "days": len(part)})
    return pd.DataFrame(rows)


def post_stockout_dip(sales: pd.DataFrame, lv: Levers, days: int = 5) -> float:
    """Average sales in the days after a restock, relative to normal (1.0)."""
    df = panel(sales, lv).sort_values(SERIES + ["date"])
    normal = df[~df["sold_out"]].groupby(SERIES)["units"].mean().rename("normal")
    df = df.merge(normal.reset_index(), on=SERIES)
    vals = []
    for _, s in df.groupby(SERIES):
        out = s["fully_out"].to_numpy()
        u = (s["units"] / s["normal"]).to_numpy()
        so = s["sold_out"].to_numpy()
        for i in range(1, len(s) - days):
            if out[i - 1] and not out[i]:
                window = [u[j] for j in range(i, i + days) if not so[j]]
                if window:
                    vals.append(np.mean(window))
    return float(np.mean(vals)) if vals else 1.0


# ---------------- what-if ----------------

def baseline(sales: pd.DataFrame, lv: Levers, key: tuple, days: int = 14, df: pd.DataFrame | None = None) -> dict:
    df = panel(sales, lv) if df is None else df
    s = df[(df["internal_code"] == key[0]) & (df["platform"] == key[1]) & (df["city"] == key[2])].sort_values("date")
    ok = s[~s["sold_out"] & s["rank"].notna()].tail(days)
    last = s.iloc[-1]
    return {
        "units": float(ok["units"].mean()) if len(ok) else 0.0,
        "rank": float(ok["rank"].mean()) if len(ok) else np.nan,
        "discount": float(ok["discount_pct"].mean()) / 100 if len(ok) else 0.0,
        "spend": float(ok["ad_spend"].mean()) if len(ok) else 0.0,
        "shelf_stock": int(last["closing_stock"]),
        "out_now": bool(last["fully_out"]),
    }


def waterfall(lv: Levers, code: str, platform: str, discount: float, cogs: float | None = None,
              margin_pct: float | None = None) -> dict:
    """Where the money from one pack goes. Discount assumed fully brand-funded."""
    ue = lv.unit_econ.set_index("internal_code").loc[code]
    mrp = float(ue["mrp"])
    cogs = float(ue["cogs_per_unit"]) if cogs is None else float(cogs)
    logistics = float(ue.get("logistics_per_unit", 0))
    pm = float(lv.terms.set_index("platform").loc[platform, "platform_margin_pct"]) if margin_pct is None else margin_pct
    price = mrp * (1 - discount)
    platform_cut = price * pm / 100
    profit = price - platform_cut - cogs - logistics
    return {
        "mrp": mrp, "discount": mrp - price, "price": price, "platform_cut": platform_cut, "platform_margin_pct": pm,
        "cogs": cogs, "logistics": logistics, "profit": profit,
        # Ads pay for themselves only above this ROAS (sales per ₹1 of ads, on selling price).
        "break_even_roas": price / profit if profit > 0 else float("inf"),
    }


def unit_margin(lv: Levers, code: str, platform: str, discount: float, cogs: float | None = None,
                margin_pct: float | None = None) -> float:
    return waterfall(lv, code, platform, discount, cogs, margin_pct)["profit"]


def scenario(fx: Effects, lv: Levers, key: tuple, base: dict, discount: float, spend: float,
             cogs: float | None = None, margin_pct: float | None = None) -> dict:
    """Before = today's terms. After = the new discount, ad spend, cost and platform margin."""
    code, platform, _ = key
    new_rank = base["rank"] + fx.ad_rank_k * (np.log1p(spend / 100) - np.log1p(base["spend"] / 100))
    new_rank = float(max(new_rank, 1.0))
    units = base["units"] * (new_rank / base["rank"]) ** fx.rank_elasticity * np.exp(
        fx.discount_coef * (discount - base["discount"]))
    w0 = waterfall(lv, code, platform, base["discount"])
    w1 = waterfall(lv, code, platform, discount, cogs, margin_pct)
    before = {"units": base["units"], "rank": base["rank"], "revenue": base["units"] * w0["price"],
              "profit": base["units"] * w0["profit"] - base["spend"], "spend": base["spend"], "unit_margin": w0["profit"]}
    after = {"units": float(units), "rank": new_rank, "revenue": float(units) * w1["price"],
             "profit": float(units) * w1["profit"] - spend, "spend": spend, "unit_margin": w1["profit"]}
    extra_spend = spend - base["spend"]
    shelf_days = base["shelf_stock"] / after["units"] if after["units"] else float("inf")
    return {"before": before, "after": after, "extra_units_14d": (after["units"] - before["units"]) * 14,
            "shelf_days": shelf_days, "waterfall_before": w0, "waterfall_after": w1,
            # Extra sales per extra ₹1 of ads (only meaningful when ad spend went up).
            "incremental_roas": (after["revenue"] - before["revenue"]) / extra_spend if extra_spend > 0 else None}


def opportunities(sales: pd.DataFrame, lv: Levers, fx: Effects, spend: float = 500, discount: float = 0.10,
                  min_units: float = 5, top: int = 10) -> pd.DataFrame:
    """Try two simple moves on every item and rank them by extra profit per day."""
    df = panel(sales, lv)
    names = dict(zip(df["internal_code"], df["product"]))
    rows = []
    for key, _ in df.groupby(SERIES):
        base = baseline(sales, lv, key, df=df)
        if base["units"] < min_units or np.isnan(base["rank"]):
            continue
        moves = []
        if base["spend"] == 0:
            moves.append((f"Ads ₹{spend:,.0f}/day", base["discount"], spend))
        if base["discount"] == 0:
            moves.append((f"{discount:.0%} off", discount, base["spend"]))
        for label, d, s in moves:
            sc = scenario(fx, lv, key, base, d, s)
            gain = sc["after"]["profit"] - sc["before"]["profit"]
            rows.append({
                "product": names[key[0]], "platform": key[1], "city": key[2], "move": label,
                "search position": f"#{sc['before']['rank']:.0f} → #{sc['after']['rank']:.0f}",
                "units/day": f"{sc['before']['units']:.0f} → {sc['after']['units']:.0f}",
                "extra profit/day": round(gain),
                "stock": "Restock first" if base["out_now"] or sc["shelf_days"] < 3 else "OK",
                "_key": key, "_discount": d, "_spend": s,
            })
    out = pd.DataFrame(rows).sort_values("extra profit/day", ascending=False, kind="stable")
    return out.head(top).reset_index(drop=True)
