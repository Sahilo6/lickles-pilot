"""Readers for the files the Blinkit portal gives: sales, stock on hand and POs.

The column names come from the portal's own screens, seen on 22 Dec 2026:
  Sales           City, Item Id, Category, SKU, Qty Sold, MRP GMV (the download
                  holds more; the tracker's raw rows were pasted from it)
  Stock on Hand   Backend Facility Name, Item Id, Item Name, Backend Quantity, Frontend Quantity
  PO Summary      PO number, Vendor, Facility, Status, Order Date, Expiry Date, PO Qty, PO value
A downloaded file can name a column a little differently from the screen, so each
column has a short list of names it may go by. The first real file of each kind
settles this; until then a file that does not fit is refused with the reason.

A file is never half read: it passes every check or it is refused.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd


class FileRejected(Exception):
    pass


def norm(c) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_")


SALES = {
    "date": ["date", "order_date", "sale_date", "sales_date"],
    "city": ["city", "city_name"],
    "item_id": ["item_id", "itemid"],
    "product_id": ["product_id"],
    "product_name": ["product_name", "item_name", "sku_name", "sku"],
    "qty_sold": ["qty_sold", "quantity_sold", "sold_qty", "units_sold"],
    "item_mrp": ["item_mrp", "mrp"],
    "mrp_gmv": ["mrp_gmv", "gmv"],
    "total_brand_fund": ["total_brand_fund", "brand_fund"],
}
STOCK = {
    "facility": ["backend_facility_name", "facility_name", "facility", "backend_facility"],
    "item_id": ["item_id", "itemid"],
    "item_name": ["item_name", "product_name", "sku_name", "name"],
    "backend_qty": ["backend_quantity", "backend_qty", "backend_inventory", "backend_inv_qty"],
    "frontend_qty": ["frontend_quantity", "frontend_qty", "frontend_inventory", "frontend_inv_qty"],
}
STOCK_NEED = ["facility", "item_id", "backend_qty", "frontend_qty"]
PO = {
    "po_number": ["po_number", "po_no", "po_id", "purchase_order_number", "po"],
    "facility": ["facility", "facility_name", "delivery_facility", "backend_facility_name"],
    "status": ["status", "po_status"],
    "order_date": ["order_date", "po_date", "created_date", "po_created_date"],
    "expiry_date": ["expiry_date", "po_expiry_date", "expiry", "valid_till"],
    "po_qty": ["po_qty", "total_qty", "quantity", "qty", "ordered_qty", "units_ordered"],
    "po_value": ["po_value", "total_value", "value", "po_amount", "total_amount"],
    "item_id": ["item_id", "itemid"],
}
PO_NEED = ["po_number", "status", "expiry_date", "po_qty"]
# Words that mark a PO as finished. The portal's own status words are not known yet;
# the page lists every status it saw so the client can say if one is wrong.
PO_CLOSED = re.compile(r"expir|cancel|clos|complet|fulfil|deliver|reject|grn", re.I)


def _rename(df: pd.DataFrame, names: dict) -> pd.DataFrame:
    df = df.rename(columns={c: norm(c) for c in df.columns})
    mapping = {}
    for target, options in names.items():
        if target in df.columns:
            continue
        hit = next((o for o in options if o in df.columns and o not in mapping), None)
        if hit:
            mapping[hit] = target
    return df.rename(columns=mapping)


def _header_score(cells, names: dict) -> int:
    got = {norm(c) for c in cells if c is not None and str(c).strip()}
    return sum(1 for options in names.values() if got & set(options))


def read_table(data: bytes | Path, name: str = "") -> pd.DataFrame:
    """CSV or Excel. Excel files may start with a title block, so the header row is
    the first of the top 15 rows that names the most known columns."""
    if isinstance(data, Path):
        name = name or data.name
        data = data.read_bytes()
    if not name.lower().endswith((".xlsx", ".xls")):
        return pd.read_csv(io.BytesIO(data))
    grid = pd.read_excel(io.BytesIO(data), header=None, nrows=15)
    best, best_row = 0, 0
    for i in range(len(grid)):
        cells = list(grid.iloc[i])
        score = max(_header_score(cells, n) for n in (SALES, STOCK, PO))
        if score > best:
            best, best_row = score, i
    return pd.read_excel(io.BytesIO(data), header=best_row)


def kind_of(df: pd.DataFrame) -> str | None:
    """sales, stock or po, from the column names. None if it is none of them."""
    cols = set(_rename(df.head(0), {}).columns)
    def has(names, need):
        return all(cols & set([k] + names[k]) for k in need)
    if has(SALES, ["date", "item_id", "qty_sold"]):
        return "sales"
    if has(STOCK, ["item_id", "backend_qty", "frontend_qty"]):
        return "stock"
    if has(PO, ["po_number", "expiry_date"]):
        return "po"
    return None


def sales_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Sales columns under the tracker's raw names. The store's check_file does the checks."""
    return _rename(df, SALES)


def _whole(series: pd.Series, label: str) -> pd.Series:
    v = pd.to_numeric(series, errors="coerce")
    if v.isna().any():
        raise FileRejected(f"{label}: {int(v.isna().sum())} rows are not numbers.")
    if (v < 0).any():
        raise FileRejected(f"{label}: {int((v < 0).sum())} rows are below zero.")
    if ((v - v.round()).abs() > 1e-9).any():
        raise FileRejected(f"{label}: some rows are not whole units.")
    return v.round().astype("int64")


def _dates(series: pd.Series, label: str) -> pd.Series:
    blank = series.isna() | (series.astype(str).str.strip() == "")
    d = pd.to_datetime(series.where(~blank), errors="coerce", dayfirst=True)
    bad = d.isna() & ~blank
    if bad.any():
        raise FileRejected(f"{label}: {int(bad.sum())} rows hold something that is not a date.")
    return d.dt.date


def stock_frame(df: pd.DataFrame, known_ids: set[int]) -> tuple[pd.DataFrame, list[dict]]:
    df = _rename(df, STOCK)
    missing = [c for c in STOCK_NEED if c not in df.columns]
    if missing:
        raise FileRejected("Not the Stock on Hand layout. Missing: " + ", ".join(missing)
                           + ". Columns found: " + ", ".join(map(str, df.columns[:12])))
    if df.empty:
        raise FileRejected("The file has no rows.")
    checks = [{"check": "Layout", "ok": True, "detail": "facility, item, backend and frontend quantity present"}]
    df = df.copy()
    ids = pd.to_numeric(df["item_id"], errors="coerce")
    if ids.isna().any():
        raise FileRejected(f"Item Id: {int(ids.isna().sum())} rows are not numbers.")
    df["item_id"] = ids.astype("int64")
    df["backend_qty"] = _whole(df["backend_qty"], "Backend Quantity")
    df["frontend_qty"] = _whole(df["frontend_qty"], "Frontend Quantity")
    checks.append({"check": "Quantities", "ok": True, "detail": "whole units, none below zero"})
    other = sorted(set(df["item_id"]) - known_ids)
    if other:
        checks.append({"check": "Item codes", "ok": False,
                       "detail": f"{len(other)} codes are not in the plan's SKU list and are left out: "
                                 + ", ".join(map(str, other[:5])) + ("…" if len(other) > 5 else "")})
        df = df[df["item_id"].isin(known_ids)]
    else:
        checks.append({"check": "Item codes", "ok": True, "detail": f"{df['item_id'].nunique()} items, all in the plan"})
    if "item_name" not in df.columns:
        df["item_name"] = ""
    df["facility"] = df["facility"].astype(str).str.strip()
    checks.append({"check": "Facilities", "ok": True, "detail": f"{df['facility'].nunique()} facilities"})
    return df[["facility", "item_id", "item_name", "backend_qty", "frontend_qty"]].reset_index(drop=True), checks


def po_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    df = _rename(df, PO)
    missing = [c for c in PO_NEED if c not in df.columns]
    if missing:
        raise FileRejected("Not the PO layout. Missing: " + ", ".join(missing)
                           + ". Columns found: " + ", ".join(map(str, df.columns[:12])))
    if df.empty:
        raise FileRejected("The file has no rows.")
    checks = [{"check": "Layout", "ok": True, "detail": "PO number, status, expiry date and quantity present"}]
    df = df.copy()
    df["po_number"] = df["po_number"].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
    if (df["po_number"].isin(["", "nan", "None"])).any():
        raise FileRejected("Some rows have no PO number.")
    # A bulk PO file can hold one row per PO or one row per item in a PO.
    key = ["po_number", "item_id"] if "item_id" in df.columns else ["po_number"]
    if df.duplicated(key).any():
        raise FileRejected(f"{int(df.duplicated(key).sum())} rows repeat a {' and '.join(key)} already in the file.")
    checks.append({"check": "No repeats", "ok": True, "detail": f"each {' and '.join(k.replace('_', ' ') for k in key)} once"})
    df["po_qty"] = _whole(df["po_qty"], "PO Qty")
    if "po_value" in df.columns:
        v = pd.to_numeric(df["po_value"], errors="coerce")
        if v.isna().any() or (v < 0).any():
            raise FileRejected("PO value: some rows are blank, not numbers or below zero.")
        df["po_value"] = v.astype(float)
    else:
        df["po_value"] = float("nan")
    df["expiry_date"] = _dates(df["expiry_date"], "Expiry Date")
    if df["expiry_date"].isna().any():
        raise FileRejected(f"Expiry Date: {int(df['expiry_date'].isna().sum())} rows are blank.")
    df["order_date"] = _dates(df["order_date"], "Order Date") if "order_date" in df.columns else None
    checks.append({"check": "Dates", "ok": True, "detail": "every expiry date read"})
    for c in ("facility", "status"):
        df[c] = df[c].astype(str).str.strip() if c in df.columns else ""
    # one row per PO
    agg = df.groupby("po_number", sort=False).agg(
        facility=("facility", "first"), status=("status", "first"), order_date=("order_date", "first"),
        expiry_date=("expiry_date", "first"), po_qty=("po_qty", "sum"), po_value=("po_value", "sum"),
        lines=("po_qty", "size")).reset_index()
    agg["open"] = ~agg["status"].str.contains(PO_CLOSED)
    checks.append({"check": "POs", "ok": True,
                   "detail": f"{len(agg)} POs, {int(agg['open'].sum())} open. Statuses seen: "
                             + ", ".join(sorted(set(agg["status"])))[:200]})
    return agg, checks


def profile(df: pd.DataFrame) -> list[dict]:
    """Column names, types and how many cells are filled. Never a value."""
    out = []
    for c in df.columns:
        s = df[c]
        out.append({"column": str(c), "type": str(s.dtype), "filled": int(s.notna().sum()),
                    "blank": int(s.isna().sum())})
    return out
