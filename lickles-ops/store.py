"""The data the app is working on right now.

It starts from the Blinkit rows already in the client's tracker, up to the day
their production plan's Sales tab stops. Rows after that day are held back and
served by the mock portal, so a fetch brings in real later days. New rows pass
the file checks before they count, and a row already held is never counted twice.
"""
from __future__ import annotations

import hashlib
import os
import threading
from datetime import date, datetime

import pandas as pd

import config
from engine import portal_files as PF
from engine import workbooks as W
from engine.portal_files import FileRejected  # noqa: F401  (imported from here by the app)

HASH_COLS = ["date", "city", "product_id", "item_id", "multiplier", "offer_type", "item_mrp",
             "brandfund_absolute_value", "qty_sold", "total_brand_fund", "system_sheet_id", "mrp_gmv"]
REQUIRED = ["date", "city", "product_id", "item_id", "item_mrp", "product_name", "qty_sold",
            "total_brand_fund", "mrp_gmv"]


def row_hashes(df: pd.DataFrame) -> pd.Series:
    def h(row):
        parts = []
        for c in HASH_COLS:
            v = row.get(c)
            if v is None or (isinstance(v, float) and pd.isna(v)):
                parts.append("")          # an empty cell hashes the same from a sheet or a CSV
                continue
            if isinstance(v, float) and v == int(v):
                v = int(v)
            parts.append(str(v))
        return hashlib.sha1("|".join(parts).encode()).hexdigest()
    return df.apply(h, axis=1)


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    # On the real portal there is nothing to hold back: start from every workbook row,
    # so the first fetch asks for the day after the tracker's last day.
    show_all = os.environ.get("LICKLES_START", "plan") == "all" or config.blinkit_mode() == "real"

    def reset(self):
        """Start again from the workbooks. Unless show_all, rows after the plan's Sales tab
        are held back, and the MOCK portal serves them to the robot."""
        with self.lock:
            self.book = W.load()
            everything = self.book.raw.drop(columns=["sheet_row"])
            self.base_end: date = (max(everything["date"]) if self.show_all
                                   else max(self.book.sales_tab["date"]))
            self.rows = everything[everything["date"] <= self.base_end].reset_index(drop=True)
            self.held = everything[everything["date"] > self.base_end].reset_index(drop=True)
            self.hashes = set(row_hashes(self.rows))
            self.batches: list[dict] = []
            self.version = 0
            self.stock: dict | None = None     # latest Stock on Hand file
            self.po: dict | None = None        # latest PO file

    def reload(self, show_all: bool):
        """New workbooks (W.use was called). Rows that came from a fetch or an upload and are
        not in the workbook rows are kept, and so is the list of files received."""
        with self.lock:
            old_book_rows = set(row_hashes(self.book.raw.drop(columns=["sheet_row"])))
            hs = row_hashes(self.rows)
            extra = self.rows[~hs.isin(old_book_rows)]
            batches, stock, po = self.batches, self.stock, self.po
            self.show_all = show_all
            self.reset()
            self.stock, self.po = stock, po
            known = {s.item_id for s in self.book.skus}
            extra = extra[extra["item_id"].isin(known)]
            if len(extra):
                ehs = row_hashes(extra)
                keep = ~ehs.isin(self.hashes)
                self.rows = pd.concat([self.rows, extra[keep][self.rows.columns]], ignore_index=True)
                self.hashes |= set(ehs[keep])
            self.batches = batches
            self.version += 1
            return {"kept_rows": int(len(extra))}

    @property
    def latest(self) -> date:
        return max(self.rows["date"])

    @property
    def first(self) -> date:
        return min(self.rows["date"])

    def check_file(self, df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
        """Checks a Blinkit sales file. Returns clean rows and the check results.
        Raises FileRejected when the file cannot be trusted."""
        checks = []
        df = PF.sales_frame(df)
        missing = [c for c in REQUIRED if c not in df.columns]
        if missing:
            raise FileRejected("Not the Blinkit sales layout. Missing columns: " + ", ".join(missing))
        checks.append({"check": "Layout", "ok": True, "detail": f"{len(df.columns)} columns, all needed ones present"})
        try:
            df = W.clean_raw(df)
        except Exception as e:
            raise FileRejected(f"A date or number could not be read: {e}") from e
        if df.empty:
            raise FileRejected("The file has no rows.")
        checks.append({"check": "Dates", "ok": True,
                       "detail": f"{min(df['date']):%d %b %Y} to {max(df['date']):%d %b %Y}"})
        known = {s.item_id for s in self.book.skus}
        unknown = sorted(set(df["item_id"]) - known)
        if unknown:
            raise FileRejected("Unknown product codes: " + ", ".join(map(str, unknown[:5])))
        checks.append({"check": "Product codes", "ok": True, "detail": f"{df['item_id'].nunique()} products, all known"})
        bad = df[(df["qty_sold"] * df["item_mrp"] - df["mrp_gmv"]).abs() > 1e-6]
        if len(bad):
            raise FileRejected(f"Quantity x MRP does not equal MRP GMV on {len(bad)} rows.")
        checks.append({"check": "Quantity x MRP = GMV", "ok": True, "detail": f"holds on all {len(df):,} rows"})
        return df, checks

    def add_rows(self, df: pd.DataFrame, source: str, filename: str) -> dict:
        with self.lock:
            df, checks = self.check_file(df)
            hs = row_hashes(df)
            inside = hs.duplicated()
            new_mask = ~hs.isin(self.hashes) & ~inside
            new = df[new_mask]
            repeats = int(len(df) - len(new))
            checks.append({"check": "Not counted twice", "ok": True,
                           "detail": (f"{repeats:,} rows already held, skipped" if repeats else "no repeats")})
            before = self.latest
            if len(new):
                self.rows = pd.concat([self.rows, new[self.rows.columns]], ignore_index=True)
                self.hashes |= set(hs[new_mask])
                self.version += 1
            batch = {
                "when": datetime.now().isoformat(timespec="seconds"), "source": source, "file": filename,
                "rows_in_file": int(len(df)), "rows_added": int(len(new)), "rows_skipped": repeats,
                "units_added": int(new["qty_sold"].sum()) if len(new) else 0,
                "from": min(df["date"]).isoformat(), "to": max(df["date"]).isoformat(),
                "new_days": sorted({d.isoformat() for d in new["date"] if d > before}),
                "checks": checks,
            }
            self.batches.insert(0, batch)
            return batch

    def add_stock(self, df: pd.DataFrame, source: str, filename: str) -> dict:
        """A Stock on Hand file replaces the last one: it is a snapshot, not a day's sales."""
        with self.lock:
            rows, checks = PF.stock_frame(df, {s.item_id for s in self.book.skus})
            when = datetime.now().isoformat(timespec="seconds")
            self.stock = {"rows": rows, "when": when, "file": filename, "source": source}
            batch = {"when": when, "source": source, "file": filename, "kind": "stock",
                     "rows_in_file": int(len(df)), "rows_added": int(len(rows)), "rows_skipped": int(len(df) - len(rows)),
                     "units_added": 0, "from": None, "to": None, "new_days": [], "checks": checks}
            self.batches.insert(0, batch)
            self.version += 1
            return batch

    def add_po(self, df: pd.DataFrame, source: str, filename: str) -> dict:
        """A PO file replaces the last one."""
        with self.lock:
            pos, checks = PF.po_frame(df)
            when = datetime.now().isoformat(timespec="seconds")
            self.po = {"rows": pos, "when": when, "file": filename, "source": source}
            batch = {"when": when, "source": source, "file": filename, "kind": "po",
                     "rows_in_file": int(len(df)), "rows_added": int(len(pos)), "rows_skipped": 0,
                     "units_added": 0, "from": None, "to": None, "new_days": [], "checks": checks}
            self.batches.insert(0, batch)
            self.version += 1
            return batch

    def add_file(self, df: pd.DataFrame, source: str, filename: str) -> dict:
        """Any of the three Blinkit files, told apart by their columns."""
        kind = PF.kind_of(df)
        if kind == "stock":
            return self.add_stock(df, source, filename)
        if kind == "po":
            return self.add_po(df, source, filename)
        return self.add_rows(df, source, filename)    # sales, or refused with the reason


STORE = Store()
