"""Read the five portal exports and turn them into one clean table.

Canonical columns: date, internal_code, product, platform, city, units,
sales_value, closing_stock. No Streamlit here: this is the part that carries
over to the real pilot, with one reader per real portal layout.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

CANONICAL = ["date", "internal_code", "product", "platform", "city", "units", "sales_value", "closing_stock"]
KEY = ["date", "internal_code", "platform", "city"]

# Each portal: the column that identifies it, how its columns map to ours,
# which sku_map column holds its product code, and how its dates are written.
PORTALS = {
    "Blinkit": {
        "id_col": "item_id",
        "cols": {"date": "date", "code": "item_id", "city": "city", "units": "qty_sold",
                 "sales_value": "gmv", "closing_stock": "inventory_at_end_of_day"},
        "map_col": "blinkit_id",
        "date_fmt": "%Y-%m-%d",
    },
    "Swiggy Instamart": {
        "id_col": "SKU Code",
        "cols": {"date": "Date", "code": "SKU Code", "city": "City", "units": "Units",
                 "sales_value": "Sales Value", "closing_stock": "Closing Stock"},
        "map_col": "instamart_code",
        "date_fmt": "yearless",  # "14-Aug"
    },
    "Zepto": {
        "id_col": "sku_id",
        "cols": {"date": "order_date", "code": "sku_id", "city": "city_name", "units": "units_sold",
                 "sales_value": "net_sales", "closing_stock": "soh"},
        "map_col": "zepto_id",
        "date_fmt": "%d/%m/%Y",
    },
    "Flipkart Minutes": {
        "id_col": "FSN",
        "cols": {"date": "Day", "code": "FSN", "city": "Location", "units": "Qty",
                 "sales_value": "Revenue", "closing_stock": "Stock"},
        "map_col": "flipkart_fsn",
        "date_fmt": "%d %b %Y",
    },
    "BB Now": {
        "id_col": "bb_sku",
        "cols": {"date": "report_date", "code": "bb_sku", "city": "city", "units": "sale_qty",
                 "sales_value": "sale_amount", "closing_stock": "stock_qty"},
        "map_col": "bb_sku",
        "date_fmt": "%d-%m-%Y",
    },
}

CITY_ALIASES = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai", "navi mumbai": "Mumbai", "thane": "Mumbai",
    "delhi ncr": "Delhi NCR", "delhi": "Delhi NCR", "new delhi": "Delhi NCR", "gurgaon": "Delhi NCR",
    "gurugram": "Delhi NCR", "noida": "Delhi NCR",
    "hyderabad": "Hyderabad", "secunderabad": "Hyderabad",
}


class PortalFileError(Exception):
    """A file we can't read. The message is meant to be shown to a person."""


@dataclass
class FileReport:
    file: str
    platform: str = ""
    rows: int = 0
    latest: pd.Timestamp | None = None
    unmapped_codes: list[str] = field(default_factory=list)
    bad_dates: int = 0
    unknown_cities: list[str] = field(default_factory=list)
    bad_numbers: int = 0   # rows skipped: units, sales or stock blank or unreadable
    merged_rows: int = 0   # rows added into another row of the same day, product and city
    error: str = ""

    def notes(self) -> list[str]:
        """Everything a person should know about a file that was read, in plain words."""
        out = []
        if self.bad_numbers:
            out.append(f"{self.bad_numbers} row(s) skipped: units, sales or stock was blank or not a number.")
        if self.bad_dates:
            out.append(f"{self.bad_dates} row(s) skipped: the date couldn't be read.")
        if self.unmapped_codes:
            out.append(f"Product code(s) not in the SKU map, skipped: {', '.join(self.unmapped_codes)}.")
        if self.unknown_cities:
            out.append(f"City name(s) not recognised, kept as written: {', '.join(self.unknown_cities)}.")
        if self.merged_rows:
            out.append(f"{self.merged_rows} row(s) added into the same day, product and city "
                       "(for example Thane into Mumbai).")
        return out


def _text(src) -> tuple[str, str]:
    """Accept a path, bytes, or an uploaded file object. Return (name, text)."""
    if isinstance(src, (str, Path)):
        p = Path(src)
        return p.name, p.read_text(encoding="utf-8-sig")
    name = getattr(src, "name", "uploaded file")
    raw = src.getvalue() if hasattr(src, "getvalue") else src.read()
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8-sig")
    return name, raw


def _find_header(lines: list[str]) -> tuple[str, int, list[str]]:
    """Find which portal this is and the line its real header is on.

    Some exports (Flipkart Minutes) have title rows above the header, so look
    at the first 15 lines for a known identifying column.
    """
    for n, line in enumerate(lines[:15]):
        cells = [c.strip().strip('"') for c in line.split(",")]
        for platform, spec in PORTALS.items():
            if spec["id_col"] in cells:
                return platform, n, cells
    return "", -1, []


def parse_yearless(values: pd.Series, reference: pd.Timestamp) -> pd.Series:
    """Parse 'DD-MMM' dates with no year.

    Each date gets the year that puts it on or before the reference date
    (plus a week of slack), so a Dec-to-Jan export lands in the right years.
    """
    ref = pd.Timestamp(reference)
    parsed = pd.to_datetime(values.astype(str).str.strip() + f"-{ref.year}", format="%d-%b-%Y", errors="coerce")
    too_late = parsed > ref + pd.Timedelta(days=7)
    parsed[too_late] = parsed[too_late] - pd.DateOffset(years=1)
    return parsed


def _number(values: pd.Series) -> pd.Series:
    """Read '1,200', '₹1,200.50' or ' 12 ' as numbers. Blank or unreadable gives NaN, never 0:
    a blank stock cell read as 0 would raise a false out-of-stock alert."""
    text = values.fillna("").astype(str).str.replace(r"(?i)rs\.?|[₹,\s]", "", regex=True)
    return pd.to_numeric(text, errors="coerce")


def read_portal(src, sku_map: pd.DataFrame, reference: pd.Timestamp | None = None) -> tuple[pd.DataFrame, FileReport]:
    """Read one portal export. Raises PortalFileError with a readable message."""
    name, text = _text(src)
    report = FileReport(file=name)
    lines = text.splitlines()
    platform, header_at, cells = _find_header(lines)
    if not platform:
        raise PortalFileError(
            f"{name}: couldn't tell which portal this is from. Expected one of these columns: "
            + ", ".join(s["id_col"] for s in PORTALS.values())
        )
    spec = PORTALS[platform]
    missing = [c for c in spec["cols"].values() if c not in cells]
    if missing:
        raise PortalFileError(
            f"{name} ({platform}): missing column {', '.join(repr(m) for m in missing)}. "
            "The portal may have changed its export layout."
        )

    raw = pd.read_csv(io.StringIO("\n".join(lines[header_at:])), dtype=str, skip_blank_lines=True)
    raw.columns = [c.strip() for c in raw.columns]
    raw = raw.dropna(how="all")
    raw = raw[raw[spec["id_col"]].fillna("").str.strip() != ""]
    c = spec["cols"]

    if spec["date_fmt"] == "yearless":
        dates = parse_yearless(raw[c["date"]], reference if reference is not None else pd.Timestamp.today())
    else:
        dates = pd.to_datetime(raw[c["date"]].str.strip(), format=spec["date_fmt"], errors="coerce")

    codes = raw[c["code"]].str.strip()
    lookup = dict(zip(sku_map[spec["map_col"]].astype(str).str.strip(), sku_map["internal_code"]))
    internal = codes.map(lookup)

    city_raw = raw[c["city"]].fillna("").str.strip()
    city = city_raw.str.lower().map(CITY_ALIASES)

    df = pd.DataFrame(
        {
            "date": dates,
            "internal_code": internal,
            "platform": platform,
            "city": city.fillna(city_raw),
            "units": _number(raw[c["units"]]),
            "sales_value": _number(raw[c["sales_value"]]),
            "closing_stock": _number(raw[c["closing_stock"]]),
        }
    )
    report.platform = platform
    report.bad_dates = int(df["date"].isna().sum())
    report.unmapped_codes = sorted(codes[internal.isna()].unique().tolist())
    report.unknown_cities = sorted(city_raw[city.isna()].unique().tolist())

    df = df.dropna(subset=["date", "internal_code"])
    numbers = ["units", "sales_value", "closing_stock"]
    bad = df[numbers].isna().any(axis=1)
    report.bad_numbers = int(bad.sum())
    df = df[~bad]
    # Two names for one city (Thane and Mumbai), or one row per dark store: add them up.
    # Keeping only one of them would undercount sales and stock without saying so.
    rows_in = len(df)
    df = df.groupby(KEY, as_index=False, sort=False)[numbers].sum()
    report.merged_rows = rows_in - len(df)
    df["units"] = df["units"].astype(int)
    df["closing_stock"] = df["closing_stock"].astype(int)
    names = dict(zip(sku_map["internal_code"], sku_map["product_name"]))
    df["product"] = df["internal_code"].map(names)
    report.rows = len(df)
    report.latest = df["date"].max() if len(df) else None
    return df[CANONICAL].reset_index(drop=True), report


def combine(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Stack frames; a later file wins when the same day appears twice."""
    if not frames:
        return pd.DataFrame(columns=CANONICAL)
    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates(subset=KEY, keep="last")
    return df.sort_values(KEY).reset_index(drop=True)


def load_folder(folder: Path, sku_map: pd.DataFrame) -> tuple[pd.DataFrame, list[FileReport]]:
    """Read every portal file in a folder. Files with full-year dates are read
    first so the yearless Instamart dates can be anchored to them."""
    files = sorted(Path(folder).glob("*_sales.csv"))
    return read_many(files, sku_map)


def read_many(sources, sku_map: pd.DataFrame, reference: pd.Timestamp | None = None,
              ) -> tuple[pd.DataFrame, list[FileReport]]:
    frames, reports, deferred = [], [], []
    for src in sources:
        name, text = _text(src)
        platform, _, _ = _find_header(text.splitlines())
        if platform and PORTALS[platform]["date_fmt"] == "yearless":
            deferred.append((name, text))
            continue
        _read_one(name, text, sku_map, reference, frames, reports)
    if deferred:
        known = [f["date"].max() for f in frames if len(f)]
        ref = max(known) if known else reference
        for name, text in deferred:
            _read_one(name, text, sku_map, ref, frames, reports)
    return combine(frames), reports


def _read_one(name, text, sku_map, reference, frames, reports):
    src = io.BytesIO(text.encode("utf-8"))
    src.name = name
    try:
        df, rep = read_portal(src, sku_map, reference)
        frames.append(df)
    except PortalFileError as e:
        rep = FileReport(file=name, error=str(e))
    except Exception as e:  # anything else still becomes a readable line, never a traceback
        rep = FileReport(file=name, error=f"{name}: couldn't read this file ({type(e).__name__}: {e}).")
    reports.append(rep)
