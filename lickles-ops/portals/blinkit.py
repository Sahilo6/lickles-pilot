"""The robot's steps on the REAL Blinkit portal (partnersbiz.com).

Used only when BLINKIT_MODE=real. The client gave written OK on 22 Dec 2026, and
the robot logs in as its own portal user (added by Lickles under Settings, Users
and Permissions), so her login and her inbox are never used.

What the portal looked like on 22 Dec 2026 (labels only, no data read):
  /app/sales            "Download Sales Data" opens a box: Select Date Range,
                        two dd/mm/yyyy fields, Cancel, Request Data
  /app/report-requests  table: Id, Report Type, Report Status, Created at, ...,
                        Actions (a download button). Types seen: "Sales Details
                        Excel", "Bulk PO Excel". Status when done: "success"
  /app/soh              "Download SOH Data"
  /app/po               "Download Bulk PO Data"; dates in ?order_date_start=&order_date_end=

Safety: the robot visits only the pages in PATHS (plus the login page) and presses
only the buttons in BUTTONS. Anything else is refused before the click. Every
request it causes that is not a plain read (not GET) is listed in the run log, so
the first runs can be checked by a person. It does not hide that it is a robot.
"""
from __future__ import annotations

import os
import re
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import TimeoutError as PWTimeout

import cloud
import config
from engine import portal_files as PF
from portals import otp
from store import STORE, FileRejected

BASE = "https://partnersbiz.com"
PATHS = {"sales": "/app/sales", "soh": "/app/soh", "po": "/app/po", "requests": "/app/report-requests"}
BUTTONS = {
    "email_mode": r"^(sign in|log ?in|continue) (via|with) e-?mail",
    "request_otp": r"(request|send|get) otp",
    "verify": r"^(verify|submit|log ?in|sign ?in|continue)\b",
    "download_sales": r"^download sales data$",
    "request_data": r"^request data$",
    "download_soh": r"^download soh data$",
    "download_po": r"^download bulk po data$",
}
NEVER = re.compile(r"add user|upload|add new product|bulk mrp|consumer offer|delete|remove|google|accept|reject", re.I)
REPORT_TYPE = {"sales": re.compile(r"sales", re.I), "po": re.compile(r"\bpo\b|purchase", re.I),
               "soh": re.compile(r"soh|stock|inventory", re.I)}
NAMES = {"sales": "sales report", "po": "PO file", "soh": "Stock on Hand file"}
POLL_SECONDS, WAIT_MINUTES = 15, 10


class Refused(Exception):
    """The robot was about to do something outside its allow-list."""


class StepFailed(Exception):
    pass


def allowed_path(url: str) -> bool:
    p = urlparse(url)
    if p.netloc and p.netloc != urlparse(BASE).netloc:
        return False
    return p.path.startswith("/login") or p.path in PATHS.values()


def allowed_button(key: str, text: str) -> bool:
    return key in BUTTONS and bool(re.search(BUTTONS[key], text.strip(), re.I)) and not NEVER.search(text)


def _goto(page, key: str, query: str = "") -> None:
    url = f"{BASE}{PATHS[key]}{query}"
    if not allowed_path(url):
        raise Refused(f"The robot may not open {PATHS.get(key, key)}.")
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_load_state("networkidle", timeout=20000)


def _controls(page) -> str:
    """Labels of the buttons and boxes on screen, for fixing a step. No digits, no addresses."""
    try:
        labels = page.evaluate("""() => [...document.querySelectorAll('button,input,[role=button]')]
          .filter(e => e.offsetParent !== null)
          .map(e => (e.innerText || e.placeholder || e.getAttribute('aria-label') || '').replace(/\\s+/g,' ').trim())
          .filter(t => t && t.length < 40 && !/\\d|@/.test(t))""")
        return ", ".join(dict.fromkeys(labels)) or "none"
    except Exception:
        return "could not be read"


def _press(page, key: str, scope=None, timeout: float = 10000) -> None:
    """Press one of the allowed buttons, found by its words, never by position."""
    where = scope or page
    pat = re.compile(BUTTONS[key], re.I)
    loc = where.get_by_role("button", name=pat)
    if not loc.count():
        loc = where.get_by_text(pat)
    try:
        loc.first.wait_for(state="visible", timeout=timeout)
    except PWTimeout:
        raise StepFailed(f"Could not find the button for '{key}'. The page shows: {_controls(page)}.")
    text = loc.first.inner_text().strip()
    if not allowed_button(key, text):
        raise Refused(f"Refused to press '{text}'.")
    loc.first.click()


def _first_visible(page, selector: str, timeout: float = 0):
    loc = page.locator(selector)
    end = time.time() + timeout / 1000
    while True:
        for i in range(loc.count()):
            if loc.nth(i).is_visible():
                return loc.nth(i)
        if time.time() >= end:
            return None
        time.sleep(0.3)


EMAIL_BOX = ("input[type=email], input[name*=mail i], input[placeholder*=mail i], "
             "input[autocomplete=email], input[autocomplete=username]")
OTP_BOX = ("input[autocomplete=one-time-code], input[name*=otp i], input[placeholder*=otp i], "
           "input[aria-label*=otp i], input[maxlength='1'], input[maxlength='6'], input[inputmode=numeric]")


def _code(route: str, since: float, emit) -> str:
    slug = "blinkit"
    if route == "inbox":
        emit(slug, "otp_wait", f"Waiting for Blinkit's code mail in the robot's inbox ({config.get('ROBOT_INBOX_USER')}).",
             route=route)
        try:
            got = otp.from_inbox(since, sender=config.get("BLINKIT_OTP_FROM"), subject=config.get("BLINKIT_OTP_SUBJECT"))
            emit(slug, "mail", "The code mail the robot found:", sender=got["sender"], subject=got["subject"],
                 received=got["received"], code=got["code"], forwarded=got["forwarded"])
            emit(slug, "otp_read", f"Code read {got['waited']:.0f} seconds after asking. The mail was deleted.", route=route)
            return got["code"]
        except Exception as e:
            why = str(e) if isinstance(e, otp.NoCode) else f"The robot's inbox could not be read ({type(e).__name__})."
            emit(slug, "otp_wait", f"{why} Falling back to the code box.", route="codebox")
    otp.expect_code(slug)
    emit(slug, "need_code", "Type the 6-digit code Blinkit mailed to the robot's login address.", route="codebox")
    code = otp.from_codebox(slug)
    emit(slug, "otp_read", "Code typed on the page.", route="codebox")
    return code


def _login(page, route: str, emit, snap) -> None:
    box = _first_visible(page, EMAIL_BOX, timeout=8000)
    if not box:
        _press(page, "email_mode")
        box = _first_visible(page, EMAIL_BOX, timeout=8000)
    if not box:
        raise StepFailed(f"No email box on the login page. The page shows: {_controls(page)}.")
    box.fill(config.get("BLINKIT_LOGIN_EMAIL"))
    snap(page, "The Blinkit login page. The robot typed its own login address.")
    asked = time.time()
    _press(page, "request_otp")
    emit("blinkit", "login", "Entered the robot's login address and asked for a code.")
    code_box = _first_visible(page, OTP_BOX, timeout=20000)
    if not code_box:
        raise StepFailed(f"No box for the code appeared. The page shows: {_controls(page)}.")
    snap(page, "The portal asks for the code it has emailed.")
    code = _code(route, asked, emit)
    code_box.click()
    page.keyboard.type(code, delay=60)        # works for one box and for six single-digit boxes
    try:
        page.wait_for_url(lambda u: "/login" not in u, timeout=6000)
    except PWTimeout:
        _press(page, "verify")
        try:
            page.wait_for_url(lambda u: "/login" not in u, timeout=30000)
        except PWTimeout:
            raise StepFailed(f"The code was not accepted. The page shows: {_controls(page)}.")


def _report_rows(page) -> list[dict]:
    """Id, type and status of each row on the Report Requests page (first page)."""
    page.locator("tbody tr").first.wait_for(timeout=20000)
    return page.evaluate("""() => {
      const heads = [...document.querySelectorAll('thead th')].map(t => t.innerText.trim().toLowerCase());
      const at = (w) => heads.findIndex(h => h.startsWith(w));
      const iId = at('id'), iType = at('report type'), iStatus = at('report status');
      return [...document.querySelectorAll('tbody tr')].map((tr, n) => {
        const td = [...tr.children];
        return {n, id: (td[iId]?.innerText || '').trim(), type: (td[iType]?.innerText || '').trim(),
                status: (td[iStatus]?.innerText || '').trim().toLowerCase()};
      });
    }""")


def _row_download(page, n: int, dest: Path) -> Path:
    i_act = page.evaluate("""() => [...document.querySelectorAll('thead th')]
        .findIndex(t => t.innerText.trim().toLowerCase() === 'actions')""")
    btn = page.locator("tbody tr").nth(n).locator("td").nth(i_act).locator("button, [role=button]").first
    with page.expect_download(timeout=60000) as dl:
        btn.click()
    return _save(dl.value, dest)


def _save(download, dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / f"{time.strftime('%Y%m%d-%H%M%S')}_{download.suggested_filename}"
    download.save_as(str(path))
    cloud.push(path, "downloads/blinkit")
    return path


def _ask_or_download(page, key: str, dest: Path) -> Path | None:
    """Press a download button. The portal either sends the file at once (returns
    its path) or files a report request (returns None; fetched later)."""
    try:
        with page.expect_download(timeout=20000) as dl:
            _press(page, key)
        return _save(dl.value, dest)
    except PWTimeout:
        return None


def _fill_dates(page, start: date, end: date) -> None:
    dlg = page.locator("[role=dialog], .dock-kit-portal").last
    boxes = dlg.locator("input[placeholder='dd/mm/yyyy']")
    boxes.first.wait_for(timeout=10000)
    if boxes.count() < 2:
        raise StepFailed(f"The date box has {boxes.count()} date fields, not 2. It shows: {_controls(page)}.")
    for i, d in enumerate((start, end)):
        b = boxes.nth(i)
        b.click()
        b.fill(d.strftime("%d/%m/%Y"))
        b.press("Tab")
    got = [boxes.nth(i).input_value() for i in range(2)]
    want = [start.strftime("%d/%m/%Y"), end.strftime("%d/%m/%Y")]
    if got != want:
        raise StepFailed(f"The date fields did not keep the dates (asked {want[0]} to {want[1]}).")


def _wait_for_reports(page, pending: dict, before: set, emit, dest: Path) -> dict:
    """Polls Report Requests until each pending report is ready, then downloads it."""
    got: dict[str, Path] = {}
    deadline = time.time() + WAIT_MINUTES * 60
    while pending and time.time() < deadline:
        _goto(page, "requests")
        rows = _report_rows(page)
        for kind in list(pending):
            mine = next((r for r in rows if r["id"] not in before and REPORT_TYPE[kind].search(r["type"])), None)
            if not mine:
                continue
            if re.search(r"fail|error|reject", mine["status"]):
                emit("blinkit", "error", f"The portal could not prepare the {NAMES[kind]} (status: {mine['status']}).")
                pending.pop(kind)
            elif mine["status"] == "success":
                emit("blinkit", "ready", f"The portal says the {NAMES[kind]} is ready.")
                got[kind] = _row_download(page, mine["n"], dest)
                emit("blinkit", "download", f"Downloaded {got[kind].name}.", file=got[kind].name)
                pending.pop(kind)
        if pending:
            time.sleep(POLL_SECONDS)
    for kind in pending:
        emit("blinkit", "error", f"The {NAMES[kind]} was not ready after {WAIT_MINUTES} minutes. "
             "It stays in Report Requests and the next run can fetch it.")
    return got


def _read(kind: str, path: Path, emit) -> dict:
    """Hands one file to the store's checks. Returns rows added and new days."""
    slug = "blinkit"
    source = "Blinkit, robot"
    try:
        df = PF.read_table(path)
        if kind == "sales":
            if df.empty:
                emit(slug, "added", "The portal has no new sale lines for these dates.", batch=None)
                return {"rows_added": 0, "new_days": []}
            batch = STORE.add_rows(df, source=source, filename=path.name)
        elif kind == "soh":
            batch = STORE.add_stock(df, source=source, filename=path.name)
        else:
            batch = STORE.add_po(df, source=source, filename=path.name)
    except FileRejected as e:
        emit(slug, "check", f"{NAMES[kind].capitalize()} rejected: {e}", ok=False)
        return {"rows_added": 0, "new_days": [], "rejected": str(e)}
    for c in batch["checks"]:
        emit(slug, "check", f"{c['check']}: {c['detail']}.", ok=c["ok"])
    if kind == "sales":
        days = batch["new_days"]
        span = (f"{date.fromisoformat(days[0]):%d %b} to {date.fromisoformat(days[-1]):%d %b}" if days else "no new days")
        emit(slug, "added", f"{batch['rows_added']:,} sale lines added ({batch['units_added']:,} units), {span}.", batch=batch)
        return {"rows_added": batch["rows_added"], "new_days": days}
    emit(slug, "added", f"{NAMES[kind].capitalize()} read: {batch['rows_added']:,} rows.", batch=None)
    return {"rows_added": 0, "new_days": []}


def run(browser, emit, snap, route: str, use_saved: bool, sessions: Path, downloads: Path, view: dict) -> dict:
    slug = "blinkit"
    missing = config.real_missing()
    if missing:
        raise StepFailed("Real mode needs these settings first: " + ", ".join(missing) + ".")
    state_file = sessions / "blinkit-real.json"
    ctx = browser.new_context(accept_downloads=True, viewport=view,
                              storage_state=str(state_file) if use_saved and state_file.exists() else None)
    page = ctx.new_page()
    sent: list[tuple[str, str]] = []

    def watch(req):
        if req.method not in ("GET", "HEAD", "OPTIONS"):
            u = urlparse(req.url)
            sent.append((req.method, u.netloc + re.sub(r"\d+", "#", u.path)))
    page.on("request", watch)
    dest = downloads / "blinkit"
    try:
        emit(slug, "start", "Opening the Blinkit portal (partnersbiz.com).")
        _goto(page, "sales")
        if "/login" in page.url:
            if use_saved and state_file.exists():
                emit(slug, "session", "The saved login has ended. Logging in again.")
            _login(page, route, emit, snap)
            sessions.mkdir(parents=True, exist_ok=True)
            ctx.storage_state(path=str(state_file))
            os.chmod(state_file, 0o600)
            cloud.push(state_file, "sessions")
            emit(slug, "login", "Logged in. The login is saved for the next run.")
        else:
            emit(slug, "session", "The saved login is still valid. No code was needed.")

        _goto(page, "requests")
        before = {r["id"] for r in _report_rows(page)} if page.locator("tbody tr").count() else set()
        pending, files = {}, {}

        start = STORE.latest + timedelta(days=1)
        end = date.today() - timedelta(days=1)
        if start <= end:
            _goto(page, "sales")
            _press(page, "download_sales")
            _fill_dates(page, start, end)
            snap(page, f"The robot asks for the sales report, {start:%d %b} to {end:%d %b}.")
            _press(page, "request_data")
            emit(slug, "request", f"Asked for the sales report, {start:%d %b} to {end:%d %b}.")
            pending["sales"] = True
        else:
            emit(slug, "request", f"Sales in the app already run to {STORE.latest:%d %b}. No sales report needed.")

        po_from, po_to = date.today() - timedelta(days=30), date.today()
        _goto(page, "po", f"?order_date_start={po_from.isoformat()}&order_date_end={po_to.isoformat()}")
        path = _ask_or_download(page, "download_po", dest)
        if path:
            files["po"] = path
            emit(slug, "download", f"Downloaded {path.name}.", file=path.name)
        else:
            pending["po"] = True
            emit(slug, "request", f"Asked for the PO file, orders from {po_from:%d %b} to {po_to:%d %b}.")

        _goto(page, "soh")
        path = _ask_or_download(page, "download_soh", dest)
        if path:
            files["soh"] = path
            emit(slug, "download", f"Downloaded {path.name}.", file=path.name)
        else:
            pending["soh"] = True
            emit(slug, "request", "Asked for the Stock on Hand file.")

        if pending:
            emit(slug, "wait", f"Waiting for the portal to prepare {', '.join(NAMES[k] for k in pending)}. "
                 f"Checking every {POLL_SECONDS} seconds.")
            files.update(_wait_for_reports(page, pending, before, emit, dest))

        total, days, ok = 0, [], True
        for kind in ("sales", "soh", "po"):
            if kind in files:
                r = _read(kind, files[kind], emit)
                total += r["rows_added"]
                days += r["new_days"]
                ok &= "rejected" not in r
        ok &= not pending
        want = {"sales"} if start <= end else set()
        ok &= want <= set(files)
        msg = (f"{total:,} sale lines added. " if total else "No new sale lines. ") + \
              f"Files read: {', '.join(NAMES[k] for k in files) or 'none'}."
        return {"ok": ok, "rows_added": total, "new_days": sorted(set(days)), "msg": msg}
    finally:
        if sent:
            counts = Counter(sent)
            emit(slug, "requests_log", "Requests this run that were not plain reads: "
                 + "; ".join(f"{m} {p} x{n}" for (m, p), n in counts.most_common(12)) + ".")
        else:
            emit(slug, "requests_log", "This run sent no requests other than plain reads.")
        ctx.close()
