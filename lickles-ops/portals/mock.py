"""MOCK seller portals, for testing the robot. They are not the real sites and
are not styled like them. Every page says MOCK.

  Blinkit MOCK           email, then an OTP sent by email, then a sales report
                         that is requested, prepared, and then downloaded
  Flipkart Minutes MOCK  email and password, one download
  BigBasket MOCK         email and password, one download

The files they serve are the client's own rows from their tracker workbook, so
nothing here is invented. Blinkit serves the sale lines for the dates asked.
The other two serve the totals typed in the tracker's tabs.
"""
from __future__ import annotations

import csv
import io
import secrets
import smtplib
import time
from datetime import date, datetime
from email.message import EmailMessage
from html import escape

from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

import config
from engine import workbooks as W
from store import STORE

router = APIRouter(prefix="/mock")

PORTALS = {
    "blinkit": {"name": "Blinkit", "login": "otp"},
    "flipkart-minutes": {"name": "Flipkart Minutes", "login": "password"},
    "bigbasket": {"name": "BigBasket", "login": "password"},
}
EMAIL = "ops@lickles-mock.example"
SESSION_MINUTES = 30
OTP_MINUTES = 5
PREPARE_SECONDS = 4

SESSIONS: dict[str, dict] = {}       # sid -> {portal, stage, expires}
REQUESTS: dict[str, list[dict]] = {}  # sid -> report requests
TEST_INBOX: list[dict] = []          # used only when no real mail is set up
LAST_MAIL: dict = {}


def mock_password() -> str:
    return config.get("MOCK_PORTAL_PASSWORD", "mock-password")


def _page(slug: str, title: str, body: str) -> HTMLResponse:
    name = PORTALS[slug]["name"]
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MOCK {escape(name)} portal</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f4f4f1;color:#1d1d1b}}
.banner{{background:#1d1d1b;color:#fff;padding:.5rem 1rem;font-weight:600;letter-spacing:.02em}}
main{{max-width:44rem;margin:2rem auto;background:#fff;border:1px solid #d8d8d2;border-radius:6px;padding:1.5rem 2rem}}
h1{{font-size:1.25rem;margin:0 0 1rem}} label{{display:block;margin:.75rem 0 .25rem;font-weight:600}}
input{{font:inherit;padding:.45rem .6rem;border:1px solid #aaa;border-radius:4px;width:16rem;max-width:100%}}
button,a.btn{{font:inherit;margin-top:1rem;padding:.5rem 1rem;border:0;border-radius:4px;background:#1d1d1b;color:#fff;cursor:pointer;text-decoration:none;display:inline-block}}
table{{border-collapse:collapse;width:100%;margin-top:1rem}} td,th{{border-bottom:1px solid #e4e4de;padding:.45rem .5rem;text-align:left}}
.muted{{color:#666}} .err{{color:#a11}} section{{margin-top:1.75rem}}
</style></head><body>
<div class="banner">MOCK portal for testing. This is not {escape(name)}.</div>
<main><h1>{escape(title)}</h1>{body}</main></body></html>""")


async def _form(request: Request) -> dict:
    """Reads a plain HTML form post without needing an extra package."""
    body = (await request.body()).decode("utf-8", "replace")
    return {k: v[0] for k, v in parse_qs(body).items()}


def _session(request: Request, slug: str) -> dict | None:
    s = SESSIONS.get(request.cookies.get(f"mock_sid_{slug}", ""))
    if s and s["portal"] == slug and s["expires"] > time.time():
        return s
    return None


def _new_session(slug: str, stage: str) -> str:
    sid = secrets.token_urlsafe(18)
    SESSIONS[sid] = {"portal": slug, "stage": stage, "expires": time.time() + SESSION_MINUTES * 60,
                     "sid": sid}
    return sid


def _redirect(url: str, slug: str | None = None, sid: str | None = None) -> RedirectResponse:
    r = RedirectResponse(url, status_code=303)
    if sid:
        r.set_cookie(f"mock_sid_{slug}", sid, httponly=True, samesite="lax", max_age=SESSION_MINUTES * 60)
    return r


def send_otp(code: str) -> dict:
    """Mails the code if a sender is set up. Otherwise it goes to the built-in
    test inbox, which only the robot's 'test' route reads."""
    info = {"time": time.time(), "code_sent": True}
    snd = config.sender()
    to = config.otp_to()
    if snd and to:
        msg = EmailMessage()
        msg["From"] = f"MOCK Blinkit portal <{snd[0]}>"
        msg["To"] = to
        msg["Subject"] = "MOCK Blinkit portal: your login code"
        msg.set_content(
            f"Your one-time login code is {code}\n\nIt is valid for {OTP_MINUTES} minutes.\n\n"
            "This mail comes from the MOCK portal used to test the Lickles ops robot. It is not from Blinkit.")
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
                s.login(*snd)
                s.send_message(msg)
            info.update({"mailed_to": to, "mailed": True})
        except Exception as e:
            info.update({"mailed": False, "mail_error": str(e)})
    else:
        info["mailed"] = False
    if not info.get("mailed"):
        TEST_INBOX.append({"time": info["time"], "code": code})
    LAST_MAIL.clear()
    LAST_MAIL.update(info)
    return info


# --------------------------------------------------------------------------- login

@router.get("/{slug}/login", response_class=HTMLResponse)
def login_page(slug: str, err: str = ""):
    if slug not in PORTALS:
        return HTMLResponse("Unknown portal", status_code=404)
    msg = f'<p class="err">{escape(err)}</p>' if err else ""
    if PORTALS[slug]["login"] == "otp":
        body = f"""{msg}<form method="post" action="/mock/{slug}/login">
<label for="email">Email</label><input id="email" name="email" type="email" required>
<div><button id="request-otp" type="submit">Request OTP</button></div></form>
<p class="muted">A 6-digit code is mailed to the account's email address.</p>"""
    else:
        body = f"""{msg}<form method="post" action="/mock/{slug}/login">
<label for="email">Email</label><input id="email" name="email" type="email" required>
<label for="password">Password</label><input id="password" name="password" type="password" required>
<div><button id="login" type="submit">Sign in</button></div></form>"""
    return _page(slug, "Sign in", body)


@router.post("/{slug}/login")
async def login_post(request: Request, slug: str):
    f = await _form(request)
    email, password = f.get("email", ""), f.get("password", "")
    if slug not in PORTALS:
        return HTMLResponse("Unknown portal", status_code=404)
    if email.strip().lower() != EMAIL:
        return _redirect(f"/mock/{slug}/login?err=Unknown+email")
    if PORTALS[slug]["login"] == "password":
        if not secrets.compare_digest(password, mock_password()):
            return _redirect(f"/mock/{slug}/login?err=Wrong+password")
        return _redirect(f"/mock/{slug}/reports", slug, _new_session(slug, "ok"))
    sid = _new_session(slug, "otp")
    code = f"{secrets.randbelow(1_000_000):06d}"
    SESSIONS[sid]["otp"] = code
    SESSIONS[sid]["otp_expires"] = time.time() + OTP_MINUTES * 60
    send_otp(code)
    return _redirect(f"/mock/{slug}/otp", slug, sid)


@router.get("/{slug}/otp", response_class=HTMLResponse)
def otp_page(request: Request, slug: str, err: str = ""):
    s = _session(request, slug)
    if not s:
        return _redirect(f"/mock/{slug}/login")
    msg = f'<p class="err">{escape(err)}</p>' if err else ""
    return _page(slug, "Enter the code", f"""{msg}<form method="post" action="/mock/{slug}/otp">
<label for="otp">6-digit code</label><input id="otp" name="otp" inputmode="numeric" autocomplete="one-time-code" required>
<div><button id="verify" type="submit">Verify</button></div></form>
<p class="muted">The code was mailed to the account's email address. It is valid for {OTP_MINUTES} minutes.</p>""")


@router.post("/{slug}/otp")
async def otp_post(request: Request, slug: str):
    otp = (await _form(request)).get("otp", "")
    s = _session(request, slug)
    if not s:
        return _redirect(f"/mock/{slug}/login")
    if s.get("otp_expires", 0) < time.time():
        return _redirect(f"/mock/{slug}/login?err=The+code+has+expired")
    if not secrets.compare_digest(otp.strip(), s.get("otp", "")):
        return _redirect(f"/mock/{slug}/otp?err=Wrong+code")
    s["stage"] = "ok"
    s.pop("otp", None)
    return _redirect(f"/mock/{slug}/reports")


# --------------------------------------------------------------------------- reports

def _logged_in(request: Request, slug: str) -> dict | None:
    s = _session(request, slug)
    return s if s and s["stage"] == "ok" else None


@router.get("/{slug}/reports", response_class=HTMLResponse)
def reports(request: Request, slug: str):
    s = _logged_in(request, slug) if slug in PORTALS else None
    if not s:
        return _redirect(f"/mock/{slug}/login")
    if slug != "blinkit":
        return _page(slug, "Reports", f"""<section><h2>Sales report</h2>
<p class="muted">Sales so far are small. This mock serves the totals typed in the tracker's tab.</p>
<a class="btn" id="download" href="/mock/{slug}/download">Download</a></section>""")
    rows = ""
    for r in REQUESTS.get(s["sid"], []):
        ready = time.time() >= r["ready_at"]
        link = (f'<a class="download" id="dl-{r["id"]}" data-range="{r["from"]}_{r["to"]}" '
                f'href="/mock/blinkit/download?id={r["id"]}">Download</a>'
                if ready else "")
        rows += (f'<tr><td>{r["from"]} to {r["to"]}</td><td class="status">{"Ready" if ready else "Preparing"}</td>'
                 f"<td>{link}</td></tr>")
    table = (f"<table><tr><th>Dates</th><th>Status</th><th></th></tr>{rows}</table>" if rows
             else '<p class="muted">No report requested yet.</p>')
    held = sorted(set(STORE.book.raw["date"]))
    return _page(slug, "Reports", f"""<section><h2>Sales report</h2>
<form method="post" action="/mock/blinkit/request">
<label for="from">From</label><input id="from" name="start" type="date" required>
<label for="to">To</label><input id="to" name="end" type="date" required>
<div><button id="request" type="submit">Request report</button></div></form>
{table}
<p class="muted">This mock holds sale lines from {held[0]:%d %b %Y} to {held[-1]:%d %b %Y}.</p></section>
<section><h2>Purchase orders, invoices, assortment</h2>
<p class="muted">Not in this mock yet. One real export of each is needed to build them.</p></section>""")


@router.post("/blinkit/request")
async def request_report(request: Request):
    f = await _form(request)
    start, end = f.get("start", ""), f.get("end", "")
    s = _logged_in(request, "blinkit")
    if not s:
        return _redirect("/mock/blinkit/login")
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        return _redirect("/mock/blinkit/reports")
    REQUESTS.setdefault(s["sid"], []).insert(0, {
        "id": secrets.token_hex(4), "from": a.isoformat(), "to": b.isoformat(),
        "ready_at": time.time() + PREPARE_SECONDS})
    return _redirect("/mock/blinkit/reports")


def _csv(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


@router.get("/{slug}/download")
def download(request: Request, slug: str, id: str = ""):
    s = _logged_in(request, slug) if slug in PORTALS else None
    if not s:
        return _redirect(f"/mock/{slug}/login")
    book = STORE.book
    if slug == "blinkit":
        req = next((r for r in REQUESTS.get(s["sid"], []) if r["id"] == id), None)
        if not req or time.time() < req["ready_at"]:
            return HTMLResponse("Report is not ready", status_code=409)
        a, b = date.fromisoformat(req["from"]), date.fromisoformat(req["to"])
        df = book.raw[(book.raw["date"] >= a) & (book.raw["date"] <= b)]
        rows = []
        for rec in df.to_dict("records"):
            # the real export has a user_email column; the mock leaves it blank
            rows.append([rec["date"].isoformat() if c == "date" else ("" if c == "user_email" or rec.get(c) is None else rec[c])
                         for c in W.RAW_COLS])
        text = _csv(W.RAW_COLS, rows)
        name = f"MOCK_blinkit_sales_{a.isoformat()}_to_{b.isoformat()}.csv"
    else:
        key = "flipkart_minutes" if slug == "flipkart-minutes" else "bigbasket"
        o = book.other_platforms[key]
        text = _csv(["code", "name", "units", "revenue", "period"],
                    [[r["code"], r["name"], r["units"], r["revenue"], o["month"]] for r in o["rows"]])
        name = f"MOCK_{slug}_sales_totals_{datetime.now():%Y-%m-%d}.csv"
    return Response(text, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
