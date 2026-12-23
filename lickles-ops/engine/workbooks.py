"""Read the client's three workbooks.

Every recipe, stock figure, yield, case size and target used by the engine is
read from a cell here. Nothing is typed into code. Each value keeps the cell it
came from so the page can show where a number started.

The files hold real client data. They live in data/real/, which git ignores.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import openpyxl
import pandas as pd

# The starting copies. DATA is the folder the app runs on right now: the starting copies,
# or the set dropped on the Sheet check tab (see use() and sheets.py).
ORIGINAL = Path(os.environ.get("LICKLES_DATA", Path(__file__).resolve().parent.parent / "data" / "real"))
DATA = ORIGINAL
FILES = {
    "tracker": "tracker.xlsx",
    "plan": "production_plan.xlsx",
    "calc": "raw_material_calculator.xlsx",
}
TITLES = {
    "tracker": "Daily Sales Tracker",
    "plan": "January–February 2027 Production Plan",
    "calc": "Raw material calculator by flavour",
}

# Columns of the Blinkit sales export, as pasted under the tracker grid.
RAW_COLS = [
    "date", "city", "product_id", "item_id", "multiplier", "offer_type", "item_mrp",
    "brandfund_absolute_value", "brandfund_absolute_input_value", "brandfund_percentage_value",
    "product_name", "l0_category_name", "l1_category_name", "l2_category_name", "brand_name",
    "p_type", "qty_sold", "total_brand_fund", "system_sheet_id", "mrp_gmv", "upload_source",
    "user_email",
]
# Kept out of memory: it names a person and no calculation needs it.
DROPPED_COLS = ["user_email"]

FLAVOUR_WORDS = [
    ("tandoori", "Tandoori Chicken"), ("shrimp", "Hot Shrimp"), ("hot n spicy", "Hot Shrimp"),
    ("wasabi", "Wasabi"), ("aglio", "Aglio Olio"), ("algio", "Aglio Olio"),
    ("schezwan", "Schezwan"), ("lemon salt", "Lemon Salt"), ("jalape", "Jalapeño"),
    ("butter garlic", "Butter Garlic"), ("peri", "Peri Peri"), ("truffle", "Truffle"),
    ("cream", "Cream Onion"),
]


def flavour_of(text: str) -> str | None:
    t = str(text).lower()
    for word, flavour in FLAVOUR_WORDS:
        if word in t:
            return flavour
    return None


def product_of(text: str) -> str:
    """'makhana' or 'chips'. Prawn crackers count as chips, as in the calculator."""
    return "makhana" if "makhana" in str(text).lower() else "chips"


def base_group_of(text: str) -> str:
    """The production plan's three base materials."""
    t = str(text).lower()
    if "makhana" in t:
        return "makhana"
    if "prawn" in t or "cracker" in t:
        return "prawn"
    return "chips"


def key_of(text: str) -> tuple[str, str]:
    return (flavour_of(text) or str(text), product_of(text))


@dataclass
class Sku:
    item_id: int
    short: str          # name in the tracker grid, e.g. "Chips wasabi"
    name: str           # name in the production plan, e.g. "Lickles Wasabi Popped Chips 20 g"
    flavour: str
    product: str        # chips | makhana
    base_group: str     # prawn | chips | makhana

    @property
    def key(self) -> tuple[str, str]:
        return (self.flavour, self.product)

    @property
    def label(self) -> str:
        return f"{self.flavour} {'makhana' if self.product == 'makhana' else 'chips'}"


@dataclass
class Book:
    skus: list[Sku]
    raw: pd.DataFrame                      # Blinkit rows, one per sale line
    sales_tab: pd.DataFrame                # the production plan's own Sales tab
    target: int
    case_size: int
    plan_order: list[str]                  # SKU names in Production!A7:A14
    by_sku: list[dict]                     # recipes on the plan's 'By SKU' tab
    pi_yield: float
    pi_kg: dict[str, float]                # PI kg by SKU name
    pack_g: float
    loss: float
    recipes: dict[str, list[dict]]         # calculator recipes: chips / makhana
    stock: dict
    pi_lines: list[dict]
    other_platforms: dict
    sources: dict[str, str] = field(default_factory=dict)

    def sku(self, item_id: int) -> Sku:
        return next(s for s in self.skus if s.item_id == item_id)

    def sku_by_name(self, name: str) -> Sku:
        return next(s for s in self.skus if s.name == name)

    def sku_by_key(self, key: tuple[str, str]) -> Sku | None:
        return next((s for s in self.skus if s.key == key), None)


def open_wb(key: str, values: bool = True):
    return openpyxl.load_workbook(DATA / FILES[key], data_only=values)


def _num(v, default=0.0) -> float:
    if v is None or v == "":
        return default
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return default


def read_blinkit_raw(ws) -> pd.DataFrame:
    """The pasted export blocks under the grid. A block starts at a header row
    whose column B says 'date'. Blank rows and repeated headers are skipped."""
    rows = []
    header_seen = False
    for r in range(1, ws.max_row + 1):
        b = ws.cell(r, 2).value
        if b == "date":
            header_seen = True
            continue
        if not header_seen or b is None:
            continue
        if not isinstance(b, (datetime, date)):
            continue
        rec = {col: ws.cell(r, 2 + i).value for i, col in enumerate(RAW_COLS)}
        rec["sheet_row"] = r
        rows.append(rec)
    df = pd.DataFrame(rows)
    df = df.drop(columns=DROPPED_COLS)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    for c in ("item_id", "product_id", "qty_sold"):
        df[c] = df[c].astype("int64")
    for c in ("item_mrp", "mrp_gmv", "total_brand_fund", "multiplier"):
        df[c] = df[c].astype(float)
    return df


def clean_raw(df: pd.DataFrame) -> pd.DataFrame:
    """Same shape for rows that arrive later from a portal file."""
    df = df.copy()
    df = df.drop(columns=[c for c in DROPPED_COLS if c in df.columns])
    df["date"] = pd.to_datetime(df["date"]).dt.date
    for c in ("item_id", "product_id", "qty_sold"):
        df[c] = pd.to_numeric(df[c]).astype("int64")
    for c in ("item_mrp", "mrp_gmv", "total_brand_fund", "multiplier"):
        df[c] = pd.to_numeric(df[c]).astype(float)
    return df


def use(folder: Path):
    """Run on the workbooks in folder from now on. The next load() reads them."""
    global DATA
    DATA = Path(folder)
    load.cache_clear()


@lru_cache(maxsize=1)
def load() -> Book:
    src: dict[str, str] = {}

    # ---- Daily Sales Tracker -------------------------------------------------
    wt = open_wb("tracker")
    ws = wt["Blinkit"]
    raw = read_blinkit_raw(ws)
    grid_names = {int(ws.cell(r, 1).value): str(ws.cell(r, 2).value) for r in range(4, 12)}
    full_names = raw.groupby("item_id")["product_name"].first().to_dict()

    # ---- Production plan -----------------------------------------------------
    wp = open_wb("plan")
    pr = wp["Production"]
    target = int(_num(pr["B3"].value)); src["target"] = "Production plan, Production!B3"
    case_size = int(_num(pr["D3"].value)); src["case_size"] = "Production plan, Production!D3"
    plan_order = [str(pr.cell(r, 1).value) for r in range(7, 15)]

    skus: list[Sku] = []
    for name in plan_order:
        item_id = next(i for i, n in full_names.items() if name.startswith(n))
        skus.append(Sku(item_id, grid_names[item_id], name, flavour_of(name), product_of(name),
                        base_group_of(name)))

    st = wp["Sales"]
    sales_tab = pd.DataFrame(
        [[c.value for c in row] for row in st.iter_rows(min_row=2, max_col=4)],
        columns=["date", "city", "sku", "units"],
    ).dropna(subset=["date"])
    sales_tab["date"] = pd.to_datetime(sales_tab["date"], format="%d %b %Y").dt.date
    sales_tab["units"] = sales_tab["units"].astype(float)

    bs = wp["By SKU"]
    by_sku = []
    for r in range(4, 12):
        label = str(bs.cell(r, 1).value)
        by_sku.append({
            "label": label, "key": key_of(label), "base_group": base_group_of(label),
            "jan_typed": _num(bs.cell(r, 2).value), "feb_typed": _num(bs.cell(r, 3).value),
            "pack_g": _num(bs.cell(r, 4).value), "base": _num(bs.cell(r, 5).value),
            "oil": _num(bs.cell(r, 6).value), "row": r,
        })
    src["plan_recipes"] = "Production plan, By SKU!D4:F11"

    pi = wp["PI YEILD"]
    pi_yield = _num(pi["B2"].value); src["pi_yield"] = "Production plan, PI YEILD!B2"
    pi_kg = {}
    for r in range(4, 12):
        sku = next(s for s in skus if s.key == key_of(pi.cell(r, 1).value))
        pi_kg[sku.name] = _num(pi.cell(r, 3).value)
    src["pi_kg"] = "Production plan, PI YEILD!C4:C11"

    # ---- Raw material calculator --------------------------------------------
    wc = open_wb("calc")
    ca = wc["Calculator"]
    pack_g = _num(ca["B3"].value); src["pack_g"] = "Raw material calculator, Calculator!B3"
    loss = _num(ca["D3"].value); src["loss"] = "Raw material calculator, Calculator!D3"

    def recipe_rows(first, last):
        return [{
            "flavour": flavour_of(ca.cell(r, 1).value) or str(ca.cell(r, 1).value),
            "label": str(ca.cell(r, 1).value), "row": r,
            "packets_typed": _num(ca.cell(r, 2).value),
            "base": _num(ca.cell(r, 8).value), "oil": _num(ca.cell(r, 9).value),
            "spice": _num(ca.cell(r, 10).value),
        } for r in range(first, last + 1)]

    recipes = {"chips": recipe_rows(5, 15), "makhana": recipe_rows(18, 28)}
    src["recipes"] = "Raw material calculator, Calculator!H5:J28"

    sp = wc["Stock & purchases"]

    def stock_rows(first, last):
        return [{"label": str(sp.cell(r, 1).value), "row": r,
                 "flavour": flavour_of(sp.cell(r, 1).value),
                 "stock": None if sp.cell(r, 2).value is None else _num(sp.cell(r, 2).value)}
                for r in range(first, last + 1)]

    stock = {
        "mode": str(sp["B3"].value),
        "pouches_per_kg": _num(sp["D3"].value),
        "seasoning": stock_rows(11, 21),
        "chip_rolls": stock_rows(24, 35),       # row 35 is Lemon Pepper, kept separate
        "makhana_rolls": stock_rows(38, 48),
        "plan_typed": [{
            "label": str(sp.cell(r, 1).value), "row": r, "flavour": flavour_of(sp.cell(r, 1).value),
            "jan_chips": _num(sp.cell(r, 2).value), "jan_makhana": _num(sp.cell(r, 3).value),
            "feb_chips": _num(sp.cell(r, 4).value), "feb_makhana": _num(sp.cell(r, 5).value),
        } for r in range(53, 64)],
        "oil": None if sp["B66"].value is None else _num(sp["B66"].value),
        "makhana": None if sp["B67"].value is None else _num(sp["B67"].value),
        "rice": None if sp["B68"].value is None else _num(sp["B68"].value),
    }
    src["stock"] = "Raw material calculator, Stock & purchases!B11:B68"

    wo = wc["What to order"]
    pi_lines = []
    for r in range(30, 38):
        label = str(wo.cell(r, 1).value)
        pi_lines.append({
            "label": label, "row": r, "key": key_of(label),
            "pi_kg": _num(wo.cell(r, 4).value),
            "rate": None if not isinstance(wo.cell(r, 5).value, (int, float)) else float(wo.cell(r, 5).value),
        })

    # ---- The two small platforms (typed totals only) ------------------------
    fk = wt["Flipkart Mins"]
    bb = wt["Big Basket"]
    other = {
        "flipkart_minutes": {
            "note": "Month totals typed by hand in the sheet. No daily rows to check against.",
            "month": "December 2026",
            "rows": [{"code": str(fk.cell(r, 1).value), "name": str(fk.cell(r, 2).value),
                      "units": _num(fk.cell(r, 3).value), "revenue": _num(fk.cell(r, 4).value)}
                     for r in range(15, 18) if fk.cell(r, 2).value],
        },
        "bigbasket": {
            "note": "Totals from a pasted pivot in the sheet. No dates on the rows.",
            "month": "not stated in the sheet",
            "rows": [{"code": str(int(bb.cell(r, 4).value)), "name": str(bb.cell(r, 5).value),
                      "units": _num(bb.cell(r, 7).value), "revenue": _num(bb.cell(r, 6).value)}
                     for r in range(16, 22) if bb.cell(r, 4).value],
        },
    }

    return Book(skus=skus, raw=raw, sales_tab=sales_tab, target=target, case_size=case_size,
                plan_order=plan_order, by_sku=by_sku, pi_yield=pi_yield, pi_kg=pi_kg,
                pack_g=pack_g, loss=loss, recipes=recipes, stock=stock, pi_lines=pi_lines,
                other_platforms=other, sources=src)
