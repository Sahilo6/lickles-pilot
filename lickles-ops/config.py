"""Settings and secrets.

Order: the environment, then a local .env file (ignored by git), then AWS
Parameter Store when LICKLES_SSM_PREFIX is set (for example /lickles-ops/).
Nothing secret is written in code.

Names used:
  LICKLES_PASSWORD            password for the app (user name: lickles)
  ROBOT_INBOX_USER            the robot's own Gmail address
  ROBOT_INBOX_APP_PASSWORD    its app password (IMAP read, and SMTP if it is also the sender)
  MOCK_SENDER_USER            Gmail address the mock portal sends the OTP mail from
  MOCK_SENDER_APP_PASSWORD    its app password
  MOCK_OTP_TO                 where the mock portal mails the OTP (the stand-in for her inbox)

  BLINKIT_MODE                mock (default) or real. real points the robot at partnersbiz.com
  BLINKIT_LOGIN_EMAIL         the robot's own portal user (added by Lickles under Users and Permissions)
  BLINKIT_OTP_FROM            optional: only take code mails from this sender
  BLINKIT_OTP_SUBJECT         optional: only take code mails whose subject holds this text
  ROBOT_HEADED                1 shows the robot's browser on screen (for the first runs on a Mac)
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def _dotenv() -> dict:
    out = {}
    f = HERE / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


@lru_cache(maxsize=1)
def _ssm() -> dict:
    prefix = os.environ.get("LICKLES_SSM_PREFIX")
    if not prefix:
        return {}
    try:
        import boto3
        client = boto3.client("ssm")
        out, token = {}, None
        while True:
            kw = {"Path": prefix, "WithDecryption": True, "Recursive": True}
            if token:
                kw["NextToken"] = token
            page = client.get_parameters_by_path(**kw)
            for p in page["Parameters"]:
                out[p["Name"].rsplit("/", 1)[-1]] = p["Value"]
            token = page.get("NextToken")
            if not token:
                return out
    except Exception as e:  # the app still runs; the page says the inbox is not connected
        print(f"Parameter Store not read: {e}")
        return {}


def get(name: str, default: str = "") -> str:
    return os.environ.get(name) or _dotenv().get(name) or _ssm().get(name) or default


def inbox_ready() -> bool:
    return bool(get("ROBOT_INBOX_USER") and get("ROBOT_INBOX_APP_PASSWORD"))


def blinkit_mode() -> str:
    return "real" if get("BLINKIT_MODE").strip().lower() == "real" else "mock"


def real_missing() -> list[str]:
    """Settings that real mode needs and does not have. Names only."""
    need = ["BLINKIT_LOGIN_EMAIL", "ROBOT_INBOX_USER", "ROBOT_INBOX_APP_PASSWORD"]
    return [n for n in need if not get(n)]


def headed() -> bool:
    return get("ROBOT_HEADED").strip() in ("1", "true", "yes")


def sender() -> tuple[str, str] | None:
    """The mock portal's mail sender. Falls back to the robot's own account."""
    u = get("MOCK_SENDER_USER") or get("ROBOT_INBOX_USER")
    p = get("MOCK_SENDER_APP_PASSWORD") if get("MOCK_SENDER_USER") else get("ROBOT_INBOX_APP_PASSWORD")
    return (u, p) if u and p else None


def otp_to() -> str:
    return get("MOCK_OTP_TO") or get("ROBOT_INBOX_USER")


def ssm_names() -> list[str]:
    """Names (never values) of the settings stored in Parameter Store."""
    return sorted(_ssm().keys())
