"""The fetch robot: logs into each seller portal, gets past the OTP, picks the
dates and downloads the sales report. Runs a real Chromium browser through
Playwright. In this demo it points at the mock portals in mock_portal.py.

For a real portal, only the PORTAL_STEPS selectors and the OTP source change
(and only with the client's written OK and a check of that portal's terms).

    python fetcher.py --from 2026-12-18 --to 2026-12-18 [--show-browser]

Prints one JSON object per line so the app can show progress live.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

import mock_portal as M

HERE = Path(__file__).parent
DOWNLOADS = HERE / "runtime" / "downloads"

# In real use these come from a secrets store, never from code.
CREDENTIALS = {slug: ("ops@yourbrand.example", M.PASSWORD) for slug in M.SLUGS}

# Selectors per portal. Real portals each need their own; the mocks share one layout.
PORTAL_STEPS = {
    slug: {"email": "#email", "password": "#password", "login": "#login", "otp": "#otp", "verify": "#verify",
           "from": "#from", "to": "#to", "download": "#download"}
    for slug in M.SLUGS
}


def emit(**kw):
    print(json.dumps(kw), flush=True)


def read_otp(slug: str, since: float, timeout: float = 15.0) -> str:
    """Wait for the login-code email. Here: the mock inbox file. In real use:
    a shared ops inbox read through the Gmail API, or a person types it."""
    end = time.time() + timeout
    while time.time() < end:
        if M.INBOX.exists():
            for line in reversed(M.INBOX.read_text().splitlines()):
                msg = json.loads(line)
                if msg["portal"] == slug and msg["time"] >= since:
                    return msg["otp"]
        time.sleep(0.2)
    raise TimeoutError("no login code arrived")


def fetch(start: date, end: date, base_url: str, slugs: list[str] | None = None, show_browser: bool = False,
          out_dir: Path = DOWNLOADS) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not show_browser, slow_mo=350 if show_browser else 0)
        for slug in slugs or list(M.SLUGS):
            name, sel = M.SLUGS[slug], PORTAL_STEPS[slug]
            t0 = time.time()
            ctx = browser.new_context(accept_downloads=True)
            page = ctx.new_page()
            try:
                emit(portal=name, step="Opening the login page")
                page.goto(f"{base_url}/{slug}/login")
                email, pw = CREDENTIALS[slug]
                page.fill(sel["email"], email)
                page.fill(sel["password"], pw)
                since = time.time() - 1
                page.click(sel["login"])
                page.wait_for_url(f"**/{slug}/otp*")
                emit(portal=name, step="Waiting for the login code email")
                code = read_otp(slug, since)
                emit(portal=name, step=f"Got code {code[:2]}****, verifying")
                page.fill(sel["otp"], code)
                page.click(sel["verify"])
                page.wait_for_url(f"**/{slug}/reports")
                emit(portal=name, step=f"Picking dates {start:%d %b} to {end:%d %b}")
                page.fill(sel["from"], start.isoformat())
                page.fill(sel["to"], end.isoformat())
                with page.expect_download() as dl:
                    page.click(sel["download"])
                path = out_dir / dl.value.suggested_filename
                dl.value.save_as(path)
                res = {"portal": name, "ok": True, "file": str(path), "seconds": round(time.time() - t0, 1)}
            except Exception as e:  # one broken portal must not stop the others
                res = {"portal": name, "ok": False, "error": f"{type(e).__name__}: {str(e).splitlines()[0]}",
                       "seconds": round(time.time() - t0, 1)}
            finally:
                ctx.close()
            emit(**res, step="Done" if res["ok"] else "Failed")
            results.append(res)
        browser.close()
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", required=True)
    ap.add_argument("--to", dest="end", required=True)
    ap.add_argument("--base-url", default=f"http://127.0.0.1:{M.PORT}")
    ap.add_argument("--show-browser", action="store_true")
    ap.add_argument("--portals", nargs="*", default=None)
    a = ap.parse_args()
    fetch(date.fromisoformat(a.start), date.fromisoformat(a.end), a.base_url, a.portals, a.show_browser)


if __name__ == "__main__":
    sys.exit(main())
