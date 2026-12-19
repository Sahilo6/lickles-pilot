"""Mock seller portals for the demo. NOT the real Blinkit, Instamart, etc.

Five fake portals, one per platform, each with a login page, an OTP step
(the code goes to a fake inbox file, like an OTP email would), a reports page
with a date range, and a CSV download in that platform's own export layout.
The fetch robot (fetcher.py) is tested against these. Pointing it at a real
portal means swapping the page selectors, with the client's written OK.

    python mock_portal.py        # serves http://127.0.0.1:8765
"""
from __future__ import annotations

import html
import json
import secrets
import tempfile
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

import generate_data as G

HERE = Path(__file__).parent
DATA = HERE / "data"
RUNTIME = HERE / "runtime"
INBOX = RUNTIME / "inbox.jsonl"
PORT = 8765
PASSWORD = "demo-password"

SLUGS = {
    "blinkit": "Blinkit",
    "instamart": "Swiggy Instamart",
    "zepto": "Zepto",
    "flipkart-minutes": "Flipkart Minutes",
    "bbnow": "BB Now",
}
COLORS = {"blinkit": "#3d5a80", "instamart": "#6a4c93", "zepto": "#2a9d8f", "flipkart-minutes": "#b5651d",
          "bbnow": "#4f772d"}
# Column a portal renames when "it changes its export layout" (for the live demo).
BREAK_RENAME = {"blinkit": ("inventory_at_end_of_day", "closing_inventory"), "instamart": ("Closing Stock", "Stock"),
                "zepto": ("soh", "stock_on_hand"), "flipkart-minutes": ("Stock", "Inventory"),
                "bbnow": ("stock_qty", "closing_qty")}

_sessions: dict[str, dict] = {}
_broken: set[str] = set()
_lock = threading.Lock()
_backend: pd.DataFrame | None = None


def backend() -> pd.DataFrame:
    global _backend
    if _backend is None:
        _backend = pd.read_csv(DATA / "_portal_backend.csv", parse_dates=["date"])
    return _backend


def export_csv(slug: str, start: str, end: str) -> str:
    platform = SLUGS[slug]
    df = backend()
    df = df[(df["platform"] == platform) & df["date"].between(pd.Timestamp(start), pd.Timestamp(end))]
    codes = G.sku_codes()
    fname, writer = G.WRITERS[platform]
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / fname
        writer(G._join(df, codes, platform), path)
        text = path.read_text()
    if slug in _broken:
        old, new = BREAK_RENAME[slug]
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if old in line.split(","):
                lines[i] = ",".join(new if c == old else c for c in line.split(","))
                break
        text = "\n".join(lines)
    return text


def write_otp(slug: str, code: str) -> None:
    RUNTIME.mkdir(exist_ok=True)
    msg = {"time": time.time(), "portal": slug, "to": "ops@yourbrand.example",
           "subject": f"{SLUGS[slug]} seller portal: your login code is {code}", "otp": code}
    with _lock, INBOX.open("a") as f:
        f.write(json.dumps(msg) + "\n")


def page(slug: str, title: str, body: str) -> str:
    color = COLORS.get(slug, "#333")
    name = SLUGS.get(slug, "Mock portals")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(name)} (mock) - {title}</title>
<style>body{{font-family:-apple-system,Arial,sans-serif;margin:0;background:#f4f5f7;color:#222}}
header{{background:{color};color:#fff;padding:14px 28px;font-size:18px;font-weight:600}}
header small{{font-weight:400;opacity:.85;margin-left:10px;font-size:13px}}
main{{max-width:460px;margin:40px auto;background:#fff;padding:28px 32px;border-radius:10px;
box-shadow:0 2px 10px rgba(0,0,0,.08)}} h2{{margin-top:0}} label{{display:block;margin:12px 0 4px;font-size:14px}}
input,select{{width:100%;padding:9px;font-size:15px;border:1px solid #ccc;border-radius:6px;box-sizing:border-box}}
button{{margin-top:18px;width:100%;padding:11px;background:{color};color:#fff;border:0;border-radius:6px;
font-size:15px;cursor:pointer}} .err{{color:#b00020}} .note{{font-size:13px;color:#666}}</style></head>
<body><header>{html.escape(name)} seller portal<small>MOCK, for a demo. Not the real site.</small></header>
<main><h2>{title}</h2>{body}</main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _session(self) -> tuple[str | None, dict | None]:
        c = SimpleCookie(self.headers.get("Cookie", ""))
        sid = c["sid"].value if "sid" in c else None
        return sid, _sessions.get(sid) if sid else None

    def _send(self, code: int, body: str, ctype="text/html; charset=utf-8", headers=None):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, to: str, headers=None):
        self.send_response(303)
        self.send_header("Location", to)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def _form(self) -> dict:
        n = int(self.headers.get("Content-Length", 0))
        return {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}

    def do_GET(self):
        u = urlparse(self.path)
        parts = [p for p in u.path.split("/") if p]
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if not parts:
            links = "".join(f'<p><a href="/{s}/login">{n}</a></p>' for s, n in SLUGS.items())
            return self._send(200, page("", "Mock portals", links))
        if parts[0] == "_admin" and len(parts) > 1 and parts[1] == "break":
            slug = q.get("slug", "")
            (_broken.add if q.get("on") == "1" else _broken.discard)(slug)
            return self._send(200, json.dumps(sorted(_broken)), "application/json")
        if parts[0] == "_admin" and len(parts) > 1 and parts[1] == "status":
            return self._send(200, json.dumps({"ok": True, "broken": sorted(_broken)}), "application/json")
        slug = parts[0]
        if slug not in SLUGS or len(parts) < 2:
            return self._send(404, page("", "Not found", "<p>No such page.</p>"))
        action = parts[1]
        sid, sess = self._session()
        if action == "login":
            body = """<form method="post"><label>Email</label><input id="email" name="email" type="email" required>
<label>Password</label><input id="password" name="password" type="password" required>
<button id="login" type="submit">Log in</button></form>"""
            return self._send(200, page(slug, "Log in", body))
        if action == "otp":
            err = '<p class="err">That code is wrong. Try again.</p>' if q.get("e") else ""
            body = f"""{err}<p class="note">We sent a 6-digit code to the registered email.</p>
<form method="post"><label>Login code</label><input id="otp" name="otp" inputmode="numeric" required>
<button id="verify" type="submit">Verify</button></form>"""
            return self._send(200, page(slug, "Enter the code", body))
        if not sess or sess.get("slug") != slug or sess.get("stage") != "ok":
            return self._redirect(f"/{slug}/login")
        if action == "reports":
            last = backend()["date"].max().strftime("%Y-%m-%d")
            body = f"""<form method="get" action="/{slug}/download"><label>Report</label>
<select id="report" name="report"><option>Sales and inventory, daily, by city</option></select>
<label>From</label><input id="from" name="from" type="date" value="{last}" required>
<label>To</label><input id="to" name="to" type="date" value="{last}" required>
<button id="download" type="submit">Download CSV</button></form>
<p class="note">Data available up to {last}.</p>"""
            return self._send(200, page(slug, "Reports", body))
        if action == "download":
            start, end = q.get("from", ""), q.get("to", "")
            try:
                text = export_csv(slug, start, end)
            except Exception as e:  # bad dates etc.
                return self._send(400, page(slug, "Error", f"<p class='err'>{html.escape(str(e))}</p>"))
            name = f"{slug.replace('-', '_')}_sales_{start}_to_{end}.csv"
            return self._send(200, text, "text/csv; charset=utf-8",
                              {"Content-Disposition": f'attachment; filename="{name}"'})
        return self._send(404, page(slug, "Not found", "<p>No such page.</p>"))

    def do_POST(self):
        parts = [p for p in urlparse(self.path).path.split("/") if p]
        if len(parts) < 2 or parts[0] not in SLUGS:
            return self._send(404, "not found", "text/plain")
        slug, action = parts[0], parts[1]
        f = self._form()
        if action == "login":
            if not f.get("email") or f.get("password") != PASSWORD:
                return self._send(401, page(slug, "Log in", "<p class='err'>Wrong email or password.</p>"))
            sid = secrets.token_hex(16)
            code = f"{secrets.randbelow(10**6):06d}"
            _sessions[sid] = {"slug": slug, "stage": "otp", "otp": code}
            write_otp(slug, code)
            return self._redirect(f"/{slug}/otp", {"Set-Cookie": f"sid={sid}; Path=/; HttpOnly"})
        if action == "otp":
            sid, sess = self._session()
            if not sess or sess.get("otp") != f.get("otp", "").strip():
                return self._redirect(f"/{slug}/otp?e=1")
            sess["stage"] = "ok"
            return self._redirect(f"/{slug}/reports")
        return self._send(404, "not found", "text/plain")


def start(port: int = PORT) -> str:
    """Start the mock portals in a background thread. Safe to call twice."""
    url = f"http://127.0.0.1:{port}"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        return url  # already running
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return url


if __name__ == "__main__":
    print("Mock portals on", start())
    while True:
        time.sleep(3600)
