"""Where the robot gets a login code. One function, three routes.

  inbox    the robot's own mailbox, read over IMAP. The code reaches it because
           the account owner forwards only the portal's OTP mail (a Gmail
           filter), or because the portal mails the robot directly.
  codebox  the run pauses and a person types the code on the app's page.
  test     the mock portal's built-in inbox. No real email. Used only until a
           mailbox is set up, and the page says so.

The robot's mailbox can log in to the portal, so it is treated as a secret:
the app password lives in Parameter Store and each code mail is deleted once read.
"""
from __future__ import annotations

import email
import imaplib
import re
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import config

ROUTES = [
    {"id": "inbox", "label": "Forwarded OTP mail",
     "detail": "Only the portal's OTP mail is forwarded to the robot's own inbox. The robot reads the code. No person is needed."},
    {"id": "codebox", "label": "Type the code here",
     "detail": "The run pauses and you type the code on this page. Nothing is forwarded."},
    {"id": "test", "label": "Built-in test inbox",
     "detail": "No real email. For testing the robot before a mailbox is connected."},
]

CODE = re.compile(r"(?<!\d)(\d{6})(?!\d)")
SUBJECT_HINT = "login code"

_boxes: dict[str, dict] = {}     # portal -> {"event": Event, "code": str}
_lock = threading.Lock()


class NoCode(Exception):
    pass


# --------------------------------------------------------------------------- code box

def expect_code(portal: str) -> None:
    with _lock:
        _boxes[portal] = {"event": threading.Event(), "code": ""}


def give_code(portal: str, code: str) -> bool:
    """Called by the page when a person types the code."""
    with _lock:
        box = _boxes.get(portal)
    if not box or not CODE.fullmatch(code.strip()):
        return False
    box["code"] = code.strip()
    box["event"].set()
    return True


def from_codebox(portal: str, timeout: float = 300) -> str:
    with _lock:
        box = _boxes.get(portal)
    if not box:
        expect_code(portal)
        box = _boxes[portal]
    if not box["event"].wait(timeout):
        raise NoCode(f"No code was typed in {int(timeout // 60)} minutes.")
    with _lock:
        _boxes.pop(portal, None)
    return box["code"]


# --------------------------------------------------------------------------- the robot's inbox

def _body_text(msg) -> str:
    if msg.is_multipart():
        parts = [p for p in msg.walk() if p.get_content_type() == "text/plain"] or \
                [p for p in msg.walk() if p.get_content_type() == "text/html"]
    else:
        parts = [msg]
    out = []
    for p in parts:
        payload = p.get_payload(decode=True) or b""
        out.append(payload.decode(p.get_content_charset() or "utf-8", "replace"))
    return re.sub(r"<[^>]+>", " ", "\n".join(out))


def match_code(msg, since_dt: datetime, sender: str = "", subject: str = "") -> dict | None:
    """The code in one mail, if the mail is new enough and passes the filters. Else None.
    Empty filters let any mail through, which is safe only for an inbox the robot owns."""
    try:
        received = parsedate_to_datetime(msg["Date"])
        if received.tzinfo is None:
            received = received.replace(tzinfo=timezone.utc)
    except Exception:
        return None
    if received < since_dt:
        return None
    if sender and sender.lower() not in str(msg["From"] or "").lower():
        return None
    if subject and subject.lower() not in str(msg["Subject"] or "").lower():
        return None
    m = CODE.search(_body_text(msg))
    if not m:
        return None
    return {"code": m.group(1), "received": received.astimezone().strftime("%H:%M:%S"),
            "subject": str(msg["Subject"] or ""), "sender": str(msg["From"] or ""),
            "forwarded": bool(msg.get("X-Forwarded-To") or msg.get("X-Forwarded-For"))}


def _quote(v: str) -> str:
    return '"' + v.replace("\\", "").replace('"', "") + '"'


def from_inbox(since: float, sender: str = "", subject: str = SUBJECT_HINT,
               timeout: float = 120, poll: float = 3.0) -> dict:
    """Waits for a code mail that arrived after `since` (epoch seconds).
    Returns {code, received, waited, subject, sender, forwarded} and deletes the mail."""
    user, pw = config.get("ROBOT_INBOX_USER"), config.get("ROBOT_INBOX_APP_PASSWORD")
    if not (user and pw):
        raise NoCode("The robot's inbox is not set up.")
    start = time.time()
    since_dt = datetime.fromtimestamp(since - 90, tz=timezone.utc)   # allow for clock differences
    day = datetime.fromtimestamp(since - 86400).strftime("%d-%b-%Y")
    query = f"(SINCE {day}" + (f" FROM {_quote(sender)}" if sender else "") + \
            (f" SUBJECT {_quote(subject)}" if subject else "") + ")"
    box = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        box.login(user, pw)
        while time.time() - start < timeout:
            box.select("INBOX")
            typ, data = box.search(None, query)
            ids = data[0].split() if typ == "OK" and data and data[0] else []
            for num in reversed(ids):
                typ, parts = box.fetch(num, "(RFC822)")
                if typ != "OK" or not parts or not parts[0]:
                    continue
                got = match_code(email.message_from_bytes(parts[0][1]), since_dt, sender, subject)
                if not got:
                    continue
                box.store(num, "+FLAGS", "\\Deleted")
                box.expunge()
                return {**got, "waited": time.time() - start}
            time.sleep(poll)
    finally:
        try:
            box.logout()
        except Exception:
            pass
    raise NoCode(f"No OTP mail reached the robot's inbox in {int(timeout)} seconds.")


def from_test_inbox(since: float, timeout: float = 15) -> str:
    from portals import mock
    end = time.time() + timeout
    while time.time() < end:
        for m in reversed(mock.TEST_INBOX):
            if m["time"] >= since - 1:
                mock.TEST_INBOX.remove(m)
                return m["code"]
        time.sleep(0.2)
    raise NoCode("The test inbox has no code.")
