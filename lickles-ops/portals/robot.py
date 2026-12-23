"""The fetch robot. A real Chromium browser (Playwright) logs in to each portal,
gets past the login code, asks for the report, waits, downloads it and hands
the file to the app's checks.

It points at the MOCK portals in portals/mock.py. With BLINKIT_MODE=real, Blinkit
uses the real portal's steps in portals/blinkit.py instead (client's written OK,
22 Dec 2026). Flipkart Minutes and BigBasket stay MOCK.
"""
from __future__ import annotations

import shutil
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

import cloud
import config
from portals import mock, otp
from store import STORE, FileRejected

HERE = Path(__file__).resolve().parent.parent
DOWNLOADS = HERE / "runtime" / "downloads"
SESSIONS = HERE / "runtime" / "sessions"
SHOTS = HERE / "runtime" / "shots"
VIEW = {"width": 1100, "height": 640}
PACE = 0.9          # seconds to hold each screen, so people watching can follow
_shot = {"run": "", "n": 0}


def _new_run() -> None:
    """A folder for this run's screenshots. Only the last three runs are kept."""
    run = time.strftime("%Y%m%d-%H%M%S")
    _shot.update(run=run, n=0)
    if SHOTS.exists():
        for old in sorted(x for x in SHOTS.iterdir() if x.is_dir())[:-2]:
            shutil.rmtree(old, ignore_errors=True)
    (SHOTS / run).mkdir(parents=True, exist_ok=True)


def _snap(page, slug: str, emit, caption: str) -> None:
    """A picture of the robot's own browser, sent to the live log."""
    try:
        _shot["n"] += 1
        name = f"{_shot['n']:02d}-{slug}.jpg"
        page.screenshot(path=str(SHOTS / _shot["run"] / name), type="jpeg", quality=72)
        emit(slug, "shot", caption, img=f"/api/shots/{_shot['run']}/{name}")
        time.sleep(PACE)
    except Exception as e:          # a picture is never worth failing a fetch
        print(f"screenshot skipped: {type(e).__name__}")

SETTINGS = {
    "blinkit": {"otp_route": None, "use_saved_login": True},   # route is chosen at first use
}
LAST_RUN: dict[str, dict] = {}


def is_real(slug: str) -> bool:
    return slug == "blinkit" and config.blinkit_mode() == "real"


def session_file(slug: str) -> Path:
    return SESSIONS / (f"{slug}-real.json" if is_real(slug) else f"{slug}.json")


def default_route(slug: str = "blinkit") -> str:
    if config.inbox_ready():
        return "inbox"
    return "codebox" if is_real(slug) else "test"


def route_for(slug: str) -> str:
    r = SETTINGS.get(slug, {}).get("otp_route")
    if r == "test" and is_real(slug):          # the test inbox belongs to the mock
        r = None
    if r == "inbox" and not config.inbox_ready():
        return default_route(slug)
    return r or default_route(slug)


def _get_code(slug: str, since: float, emit) -> str:
    route = route_for(slug)
    if route == "inbox":
        user = config.get("ROBOT_INBOX_USER")
        emit(slug, "otp_wait", f"Waiting for the OTP mail in the robot's inbox ({user}).", route=route)
        try:
            got = otp.from_inbox(since)
            how = "forwarded from the account's inbox" if got["forwarded"] else "in the robot's inbox"
            emit(slug, "mail", "The OTP mail the robot found:", sender=got.get("sender", ""),
                 subject=got.get("subject", ""), received=got["received"], code=got["code"],
                 forwarded=got["forwarded"])
            emit(slug, "otp_read", f"Code read from the mail that arrived {how} at {got['received']}, "
                 f"{got['waited']:.0f} seconds after asking. The mail was deleted.", route=route,
                 secs=round(got["waited"], 1), forwarded=got["forwarded"])
            return got["code"]
        except otp.NoCode as e:
            emit(slug, "otp_wait", f"{e} Falling back to the code box.", route="codebox")
            route = "codebox"
        except Exception as e:
            emit(slug, "otp_wait", f"The robot's inbox could not be read ({type(e).__name__}). "
                 "Falling back to the code box.", route="codebox")
            route = "codebox"
    if route == "test":
        code = otp.from_test_inbox(since)
        emit(slug, "otp_read", "Code read from the built-in test inbox. No real email is connected yet.",
             route=route)
        return code
    otp.expect_code(slug)
    sent = mock.LAST_MAIL
    where = (f"It was mailed to {sent['mailed_to']}." if sent.get("mailed")
             else "No mail is set up, so for this mock the code is shown here.")
    extra = {} if sent.get("mailed") else {"hint": next((m["code"] for m in reversed(mock.TEST_INBOX)), None)}
    emit(slug, "need_code", f"Type the 6-digit code. {where}", route="codebox", **extra)
    code = otp.from_codebox(slug)
    emit(slug, "otp_read", "Code typed on the page.", route="codebox")
    return code


def _blinkit(browser, base: str, emit) -> dict:
    slug = "blinkit"
    state_file = SESSIONS / f"{slug}.json"
    use_saved = SETTINGS[slug]["use_saved_login"] and state_file.exists()
    ctx = browser.new_context(accept_downloads=True, viewport=VIEW,
                              storage_state=str(state_file) if use_saved else None)
    page = ctx.new_page()
    try:
        emit(slug, "start", "Opening the Blinkit MOCK portal.")
        page.goto(f"{base}/mock/{slug}/reports")
        if "/login" in page.url:
            if use_saved:
                emit(slug, "session", "The saved login has ended. Logging in again.")
            page.fill("#email", mock.EMAIL)
            _snap(page, slug, emit, "The login page. The robot typed the account's email.")
            asked = time.time()
            page.click("#request-otp")
            page.wait_for_url("**/otp*", timeout=30000)
            emit(slug, "login", "Entered the email and asked for an OTP.")
            _snap(page, slug, emit, "The portal now asks for the 6-digit code it has emailed.")
            code = _get_code(slug, asked, emit)
            page.fill("#otp", code)
            _snap(page, slug, emit, "The robot typed the code from the email. Next it presses Verify.")
            page.click("#verify")
            page.wait_for_url("**/reports*", timeout=15000)
            SESSIONS.mkdir(parents=True, exist_ok=True)
            ctx.storage_state(path=str(state_file))
            cloud.push(state_file, "sessions")
            emit(slug, "login", "Logged in. The login is saved for the next run.")
        else:
            emit(slug, "session", "The saved login is still valid. No code was needed.")

        start = STORE.latest + timedelta(days=1)
        end = max(start, date.today() - timedelta(days=1))
        page.fill("#from", start.isoformat())
        page.fill("#to", end.isoformat())
        _snap(page, slug, emit, f"Logged in. The robot asks for the sales report, {start:%d %b} to {end:%d %b}.")
        page.click("#request")
        emit(slug, "request", f"Asked for the sales report, {start:%d %b} to {end:%d %b}.")
        # wait for the row with these dates, not an older report that is already ready
        mine = f'a.download[data-range="{start.isoformat()}_{end.isoformat()}"]'
        link = page.locator(mine).first
        deadline = time.time() + 60
        while not link.count():
            if time.time() > deadline:
                raise PWTimeout("The report was not ready in 60 seconds.")
            time.sleep(1)
            page.reload()
            link = page.locator(mine).first
        emit(slug, "ready", "The portal says the report is ready.")
        _snap(page, slug, emit, "The portal has prepared the report. The robot downloads it.")
        DOWNLOADS.mkdir(parents=True, exist_ok=True)
        with page.expect_download() as dl:
            link.click()
        path = DOWNLOADS / dl.value.suggested_filename
        dl.value.save_as(str(path))
        cloud.push(path, "downloads")
        emit(slug, "download", f"Downloaded {path.name}.", file=path.name)

        df = pd.read_csv(path)
        if df.empty:
            emit(slug, "added", "The portal has no new sale lines for these dates.", batch=None)
            return {"ok": True, "rows_added": 0, "new_days": [], "msg": "No new rows on the portal."}
        if "date" in df.columns:
            covered = pd.to_datetime(df["date"], errors="coerce").dropna()
            if len(covered) and covered.max().date() < end:
                emit(slug, "download", f"The report holds sales up to {covered.max():%d %b}. "
                     f"The portal has nothing later yet.")
        try:
            batch = STORE.add_rows(df, source="Blinkit MOCK, robot", filename=path.name)
        except FileRejected as e:
            emit(slug, "check", f"File rejected: {e}", ok=False)
            return {"ok": False, "rows_added": 0, "new_days": [], "msg": f"File rejected: {e}"}
        for c in batch["checks"]:
            emit(slug, "check", f"{c['check']}: {c['detail']}.", ok=c["ok"])
        days = batch["new_days"]
        span = (f"{date.fromisoformat(days[0]):%d %b} to {date.fromisoformat(days[-1]):%d %b}" if days else "no new days")
        msg = f"{batch['rows_added']:,} sale lines added ({batch['units_added']:,} units), {span}."
        emit(slug, "added", msg, batch=batch)
        return {"ok": True, "rows_added": batch["rows_added"], "new_days": days, "msg": msg}
    finally:
        ctx.close()


def _password_portal(browser, base: str, slug: str, emit) -> dict:
    name = mock.PORTALS[slug]["name"]
    key = "flipkart_minutes" if slug == "flipkart-minutes" else "bigbasket"
    ctx = browser.new_context(accept_downloads=True, viewport=VIEW)
    page = ctx.new_page()
    try:
        emit(slug, "start", f"Opening the {name} MOCK portal.")
        page.goto(f"{base}/mock/{slug}/login")
        page.fill("#email", mock.EMAIL)
        page.fill("#password", mock.mock_password())
        _snap(page, slug, emit, f"The {name} login page. Email and password, no OTP.")
        page.click("#login")
        page.wait_for_url("**/reports*", timeout=15000)
        emit(slug, "login", "Logged in with email and password. This portal has no OTP.")
        _snap(page, slug, emit, f"Logged in to {name}. The robot downloads the sales file.")
        DOWNLOADS.mkdir(parents=True, exist_ok=True)
        with page.expect_download() as dl:
            page.click("#download")
        path = DOWNLOADS / dl.value.suggested_filename
        dl.value.save_as(str(path))
        cloud.push(path, "downloads")
        emit(slug, "download", f"Downloaded {path.name}.", file=path.name)
        df = pd.read_csv(path)
        sheet = STORE.book.other_platforms[key]["rows"]
        same = (len(df) == len(sheet) and all(
            abs(float(a["units"]) - float(b["units"])) < 1e-9 and abs(float(a["revenue"]) - float(b["revenue"])) < 1e-9
            for a, b in zip(df.to_dict("records"), sheet)))
        emit(slug, "check", f"{len(df)} rows of totals. " + ("They equal the totals typed in your sheet."
             if same else "They differ from the totals typed in your sheet."), ok=same)
        msg = (f"{len(df)} total rows read ({int(df['units'].sum())} units). Not added to the daily tracker: "
               "the file has no dates. A real export is needed.")
        emit(slug, "added", msg, batch=None)
        return {"ok": True, "rows_added": 0, "new_days": [], "msg": msg}
    finally:
        ctx.close()


def run(slugs: list[str], base: str, emit) -> dict:
    """Runs the chosen portals one after another. `emit(portal, step, msg, **more)`."""
    total, days, ok = 0, [], True
    _new_run()
    with sync_playwright() as p:
        headed = config.headed()
        browser = p.chromium.launch(headless=not headed, slow_mo=250 if headed else 0,
                                    args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            for slug in slugs:
                if slug not in mock.PORTALS:
                    continue
                t0 = time.time()
                try:
                    if is_real(slug):
                        from portals import blinkit
                        res = blinkit.run(browser, emit, lambda page, cap: _snap(page, slug, emit, cap),
                                          route=route_for(slug), use_saved=SETTINGS[slug]["use_saved_login"],
                                          sessions=SESSIONS, downloads=DOWNLOADS, view=VIEW)
                    elif slug == "blinkit":
                        res = _blinkit(browser, base, emit)
                    else:
                        res = _password_portal(browser, base, slug, emit)
                except Exception as e:
                    res = {"ok": False, "rows_added": 0, "new_days": [], "msg": f"{type(e).__name__}: {str(e).splitlines()[0][:200]}"}
                    emit(slug, "error", res["msg"])
                res["when"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                res["seconds"] = round(time.time() - t0, 1)
                LAST_RUN[slug] = res
                emit(slug, "done", f"Finished in {res['seconds']:.0f} seconds.", ok=res["ok"])
                total += res["rows_added"]
                days += res["new_days"]
                ok &= res["ok"]
        finally:
            browser.close()
    return {"ok": ok, "rows_added": total, "new_days": sorted(set(days))}
