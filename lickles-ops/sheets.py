"""Sheet check: the three workbooks the page checks, new copies dropped on the page, and the fix.

The set being checked lives in runtime/sheets/current/ (git ignores runtime/). It starts as
a copy of the starting workbooks in data/real/. A workbook dropped on the page is told
apart by its tabs and replaces its own kind in the set, after the check has read the new
set without an error. "Fix all" runs checks/correct.py on the set in a fresh process and
writes the corrected files, the change list and a zip.

Once a workbook has been dropped, the whole app runs on the set: the tracker, plan and
calculator tabs, the search bar and the MOCK portal. A dropped tracker shows every day it
holds (nothing is held back for the MOCK fetch). Rows that came from a fetch or an upload
and are not in the workbook are kept. "Back to the starting copies" undoes all of it.
On AWS the set is copied to the private bucket under sheets/current/, so a restart keeps it.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import zipfile
from datetime import datetime
from pathlib import Path

import cloud
from checks.correct import check_folder
from engine import workbooks as W

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ.get("LICKLES_SHEETS_DIR", HERE / "runtime" / "sheets"))
CURRENT = BASE / "current"
PENDING = BASE / "pending"
FIXED = BASE / "fixed"
META = CURRENT / "sheets.json"
S3_PREFIX = "sheets/current"
LOCK = threading.Lock()
MAX_BYTES = 30_000_000

# Tabs that tell the three workbooks apart.
SIGNS = {
    "tracker": {"Blinkit"},
    "plan": {"Production", "By SKU"},
    "calc": {"Calculator", "Stock & purchases"},
}
_result: dict | None = None
_last_fix: dict | None = None


class SheetError(Exception):
    """A message for the page."""


def _meta() -> dict:
    return json.loads(META.read_text()) if META.exists() else {}


def _save_meta(m: dict):
    CURRENT.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps(m, indent=1))


def _ensure(refresh: bool = False):
    """The set starts as the starting workbooks. refresh: copy those again for every
    workbook that was not dropped, in case data/real/ has newer files."""
    CURRENT.mkdir(parents=True, exist_ok=True)
    m = _meta()
    for key, fname in W.FILES.items():
        dropped = m.get(key, {}).get("source") == "upload"
        if not (CURRENT / fname).exists() or (refresh and not dropped):
            shutil.copy(W.ORIGINAL / fname, CURRENT / fname)
            m[key] = {"source": "app", "name": fname, "at": None}
    _save_meta(m)


def dropped() -> set[str]:
    return {k for k, v in _meta().items() if v.get("source") == "upload"}


def _activate() -> dict:
    """Point the app at the set (or back at the starting copies) and rebuild its sale lines."""
    from store import STORE
    keys = dropped()
    folder = CURRENT if keys else W.ORIGINAL
    before = W.DATA
    W.use(folder)
    try:
        W.load()
    except Exception as e:
        W.use(before)
        raise SheetError(f"The app could not run on these workbooks, so nothing changed: {e}")
    kept = STORE.reload(show_all="tracker" in keys or os.environ.get("LICKLES_START") == "all")
    return {"runs_on": "dropped" if keys else "starting", "data_from": STORE.first.isoformat(),
            "data_through": STORE.latest.isoformat(), "rows": int(len(STORE.rows)), **kept}


def _push():
    """Best effort copy of the set to the private bucket (only on AWS)."""
    for f in sorted(CURRENT.iterdir()):
        if f.is_file():
            cloud.push(f, S3_PREFIX)


def restore():
    """At start: run on the dropped set if there is one (pulled from the bucket on AWS)."""
    if cloud.BUCKET:
        try:
            cloud.pull(S3_PREFIX, CURRENT)
        except Exception as e:
            print(f"Sheet set not fetched from the bucket: {type(e).__name__}")
    with LOCK:
        _ensure(refresh=True)
        if dropped():
            try:
                info = _activate()
                print(f"Running on the dropped workbooks: {', '.join(sorted(dropped()))}; "
                      f"sales to {info['data_through']}")
            except SheetError as e:
                print(f"Dropped workbooks not used: {e}")


def tab_names(data: bytes) -> list[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            wb = z.read("xl/workbook.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError):
        raise SheetError("This is not an Excel workbook (.xlsx). In Google Sheets use "
                         "File, Download, Microsoft Excel.")
    return [n.replace("&amp;", "&") for n in re.findall(r'<sheet [^>]*name="([^"]+)"', wb)]


def identify(data: bytes) -> str:
    tabs = set(tab_names(data))
    hits = [k for k, sign in SIGNS.items() if sign <= tabs]
    if len(hits) != 1:
        raise SheetError("This workbook is not one of the three the check knows. It has the tabs "
                         + ", ".join(sorted(tabs)) + ". The tracker has a Blinkit tab, the production "
                         "plan has Production and By SKU, the calculator has Calculator and Stock & purchases.")
    return hits[0]


def add(name: str, data: bytes) -> dict:
    """Hold one dropped workbook until the next check."""
    if len(data) > MAX_BYTES:
        raise SheetError("The file is larger than 30 MB.")
    key = identify(data)
    PENDING.mkdir(parents=True, exist_ok=True)
    (PENDING / W.FILES[key]).write_bytes(data)
    m = json.loads((PENDING / "names.json").read_text()) if (PENDING / "names.json").exists() else {}
    m[key] = name
    (PENDING / "names.json").write_text(json.dumps(m))
    return {"key": key, "title": W.TITLES[key], "name": name}


def check_pending() -> dict:
    """Check the set with the held workbooks in it. Keep them only if the check could read them."""
    global _result, _last_fix
    with LOCK:
        _ensure()
        names = json.loads((PENDING / "names.json").read_text()) if (PENDING / "names.json").exists() else {}
        if not names:
            raise SheetError("No workbook is waiting to be checked.")
        stage = BASE / "stage"
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(CURRENT, stage)
        for key in names:
            shutil.copy(PENDING / W.FILES[key], stage / W.FILES[key])
        shutil.rmtree(PENDING, ignore_errors=True)
        try:
            res = check_folder(stage)
        except Exception as e:
            shutil.rmtree(stage, ignore_errors=True)
            raise SheetError("The check could not read the new file, so the last checked copy stays. "
                             f"What stopped it: {e}")
        old = BASE / "previous"
        shutil.rmtree(old, ignore_errors=True)
        CURRENT.rename(old)
        stage.rename(CURRENT)
        m = _meta()
        at = datetime.now().isoformat(timespec="seconds")
        for key, name in names.items():
            m[key] = {"source": "upload", "name": name, "at": at}
        _save_meta(m)
        try:
            app = _activate()
        except SheetError:
            shutil.rmtree(CURRENT)              # put the last set back
            old.rename(CURRENT)
            raise
        shutil.rmtree(old, ignore_errors=True)
        _result = res
        _last_fix = None
        _push()
        return {"accepted": [{"key": k, "title": W.TITLES[k], "name": n} for k, n in names.items()],
                "app": app}


def reset() -> dict:
    """Back to the starting workbooks, for the check and for the whole app."""
    global _result, _last_fix
    with LOCK:
        shutil.rmtree(CURRENT, ignore_errors=True)
        shutil.rmtree(PENDING, ignore_errors=True)
        _ensure()
        app = _activate()
        _result = None
        _last_fix = None
        if cloud.BUCKET:
            cloud.push(META, S3_PREFIX)     # the bucket's set now says: nothing dropped
        return app


def current() -> dict:
    """The check of the set, with which files it covers and what Fix all would do."""
    global _result
    with LOCK:
        _ensure()
        if _result is None:
            _result = check_folder(CURRENT)
        res = dict(_result)
    m = _meta()
    res["files"] = [{"key": k, "title": W.TITLES[k], **m.get(k, {"source": "app"})} for k in W.FILES]
    fixable = [i for i in res["issues"] if i.get("auto")]
    res["fixable"] = [{"title": i["title"], "level": i["level"], "workbook": i["workbook"]} for i in fixable]
    res["left_alone"] = [{"title": i["title"], "level": i["level"]} for i in res["issues"]
                         if i["level"] in ("error", "warning") and not i.get("auto")]
    res["can_fix"] = bool(shutil.which("soffice"))
    res["last_fix"] = _last_fix
    return res


def fix(desktop: Path | None) -> dict:
    """Correct the set. Writes runtime/sheets/fixed/<stamp>/, a zip of it and, if given, a copy on the Desktop."""
    global _last_fix
    if not shutil.which("soffice"):
        raise SheetError("Fixing needs LibreOffice for the recalculation, and this server does not have it. "
                         "Run the app on the laptop to fix.")
    if not LOCK.acquire(blocking=False):
        raise SheetError("A check or a fix is already running. Try again in a minute.")
    try:
        _ensure()
        stamp = datetime.now().strftime("%Y-%m-%d %H.%M.%S")
        out = FIXED / stamp
        shutil.rmtree(FIXED, ignore_errors=True)       # keep only the latest
        env = {**os.environ, "LICKLES_DATA": str(CURRENT)}
        run = subprocess.run([sys.executable, "-W", "ignore", "-m", "checks.correct", "--out", str(out), "--json"],
                             cwd=HERE, env=env, capture_output=True, text=True, timeout=900)
        if run.returncode:
            lines = [x for x in (run.stderr or run.stdout).strip().splitlines() if x.strip()]
            raise SheetError("The fix stopped: " + (lines[-1] if lines else "no message"))
        summary = json.loads(run.stdout.strip().splitlines()[-1])
        folder_name = f"Lickles corrected sheets ({datetime.now():%-d %b %Y %H.%M})"
        zpath = FIXED / f"{folder_name}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.iterdir()):
                z.write(f, f"{folder_name}/{f.name}")
        summary["zip_name"] = zpath.name
        summary["saved_to"] = None
        if desktop is not None:
            dest = desktop / folder_name
            n = 2
            while dest.exists():
                dest = desktop / f"{folder_name} ({n})"
                n += 1
            shutil.copytree(out, dest)
            summary["saved_to"] = str(dest)
        summary.pop("folder", None)
        _last_fix = summary
        return summary
    finally:
        LOCK.release()


def fixed_zip() -> Path | None:
    zips = sorted(FIXED.glob("*.zip")) if FIXED.exists() else []
    return zips[-1] if zips else None
