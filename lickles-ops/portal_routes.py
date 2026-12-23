"""Portal fetch: the mock portals, the robot's live log, the code box and settings."""
from __future__ import annotations

import json
import os
import queue
import re
import urllib.request
import threading
import time
from datetime import date, timedelta

from fastapi import Body, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

import config
from portals import mock, otp, robot
from store import STORE

RUNNING = threading.Lock()
NEEDS_SAMPLE = "Needs one real export so the reader and its checks can be built. Nothing is made up."


def portals_view() -> dict:
    inbox = config.inbox_ready()
    real = config.blinkit_mode() == "real"
    routes = [r for r in otp.ROUTES if (r["id"] != "test" or not (inbox or real)) and (r["id"] != "inbox" or inbox)]
    waiting = sorted({d for d in STORE.book.raw["date"] if d > STORE.latest})
    if waiting:
        wtxt = (f"{len(waiting)} days on the portal that the app does not have yet: "
                f"{waiting[0]:%d %b} to {waiting[-1]:%d %b}.")
    else:
        wtxt = "The app has every day the portal holds."
    out = []
    for slug, p in mock.PORTALS.items():
        is_otp = p["login"] == "otp"
        card = {
            "slug": slug, "name": p["name"], "mock": True,
            "login": "Email and OTP by email" if is_otp else "Email and password",
            "url": f"/mock/{slug}/login", "last_run": robot.LAST_RUN.get(slug),
        }
        if is_otp and robot.is_real(slug):
            nxt = STORE.latest + timedelta(days=1)
            yday = date.today() - timedelta(days=1)
            card.update({
                "name": "Blinkit", "mock": False, "real": True, "url": "",
                "login": "Email and OTP by email, as the robot's own portal user",
                "otp_route": robot.route_for(slug),
                "use_saved_login": robot.SETTINGS[slug]["use_saved_login"],
                "saved_login": robot.session_file(slug).exists(),
                "inbox_ready": inbox, "inbox": config.get("ROBOT_INBOX_USER") if inbox else None,
                "missing": config.real_missing(),
                "reports": [
                    {"id": "sales", "name": "Sales report", "state": "ready",
                     "note": "Requested by date range, prepared under Report Requests, then downloaded."},
                    {"id": "soh", "name": "Stock on Hand", "state": "ready",
                     "note": "Read from the column names on the portal's screen. The first real file confirms them."},
                    {"id": "po", "name": "Purchase orders", "state": "ready",
                     "note": "Orders from the last 30 days. Read from the screen's column names until the first real file."},
                    {"id": "invoice", "name": "Invoices", "state": "needs_sample", "note": NEEDS_SAMPLE},
                    {"id": "assortment", "name": "Assortment", "state": "needs_sample", "note": NEEDS_SAMPLE},
                ],
                "waiting": {"days": [], "text": (f"Fetch now asks for sales from {nxt:%d %b} to {yday:%d %b}."
                                                 if nxt <= yday else "Sales are up to yesterday.")},
            })
        elif is_otp:
            card.update({
                "otp_route": robot.route_for(slug),
                "use_saved_login": robot.SETTINGS[slug]["use_saved_login"],
                "saved_login": (robot.SESSIONS / f"{slug}.json").exists(),
                "inbox_ready": inbox,
                "inbox": config.get("ROBOT_INBOX_USER") if inbox else None,
                "otp_mail_to": config.otp_to() if config.sender() else None,
                "reports": [
                    {"id": "sales", "name": "Sales report", "state": "ready",
                     "note": "Requested, prepared by the portal, then downloaded."},
                    {"id": "po", "name": "Purchase orders", "state": "needs_sample", "note": NEEDS_SAMPLE},
                    {"id": "invoice", "name": "Invoices", "state": "needs_sample", "note": NEEDS_SAMPLE},
                    {"id": "assortment", "name": "Assortment", "state": "needs_sample", "note": NEEDS_SAMPLE},
                ],
                "waiting": {"days": [d.isoformat() for d in waiting], "text": wtxt},
            })
        else:
            card.update({
                "reports": [{"id": "sales", "name": "Sales report", "state": "totals_only",
                             "note": "Totals only for now. Daily rows need one real export."}],
                "waiting": {"days": [], "text": "Little sales so far."},
            })
        out.append(card)
    return {
        "running": RUNNING.locked(),
        "schedule": {"on": False, "text": "Runs when you press Fetch now. A daily 07:00 run is the next step."},
        "otp_routes": routes, "portals": out,
        "real": real,
        "note": ("Blinkit is the real portal. Flipkart Minutes and BigBasket are still MOCK." if real else
                 "These are MOCK portals. The robot does not touch a real portal until Lickles gives a written OK."),
    }


def reset():
    robot.LAST_RUN.clear()
    mock.REQUESTS.clear()
    mock.TEST_INBOX.clear()


def where_view() -> dict:
    """Facts about where the app runs, read live. On AWS: the task, the bucket, the
    settings store. Never a secret value, and never the account number."""
    out = {"on_aws": False, "inbox_ready": config.inbox_ready()}
    meta = os.environ.get("ECS_CONTAINER_METADATA_URI_V4")
    if not meta:
        return out
    out["on_aws"] = True
    out["region"] = os.environ.get("AWS_DEFAULT_REGION", "")
    try:
        t = json.load(urllib.request.urlopen(meta + "/task", timeout=3))
        lim = t.get("Limits") or {}
        out["task"] = {"launch": t.get("LaunchType", "FARGATE"), "zone": t.get("AvailabilityZone", ""),
                       "cpu": lim.get("CPU"), "memory_mb": lim.get("Memory"),
                       "started": t.get("PullStartedAt") or t.get("StartedAt") or ""}
    except Exception as e:
        out["task_error"] = type(e).__name__
    bucket = os.environ.get("LICKLES_S3_BUCKET", "")
    if bucket:
        try:
            import boto3
            s3 = boto3.client("s3")
            objs = []
            for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket):
                objs += page.get("Contents", [])
            groups = {}
            for o in objs:
                groups.setdefault(o["Key"].split("/", 1)[0], []).append(o)
            latest = sorted((o for o in groups.get("downloads", [])), key=lambda o: o["LastModified"], reverse=True)[:5]
            out["bucket"] = {
                "name": re.sub(r"\d{12}", "…", bucket),
                "counts": {k: len(v) for k, v in groups.items()},
                "latest": [{"name": o["Key"].split("/", 1)[1], "kb": round(o["Size"] / 1024, 1),
                            "when": o["LastModified"].astimezone().strftime("%d %b, %H:%M")} for o in latest]}
        except Exception as e:
            out["bucket_error"] = type(e).__name__
    out["settings"] = config.ssm_names()
    try:
        import ask_model
        out["ask_model"] = ask_model.status()
    except Exception:
        pass
    return out


def attach(app):
    app.include_router(mock.router)

    @app.get("/api/where")
    def api_where():
        return where_view()

    @app.get("/api/shots/{run}/{name}")
    def api_shot(run: str, name: str):
        if not re.fullmatch(r"\d{8}-\d{6}", run) or not re.fullmatch(r"\d{2}-[a-z-]+\.jpg", name):
            raise HTTPException(404, "No such picture.")
        path = robot.SHOTS / run / name
        if not path.is_file():
            raise HTTPException(404, "No such picture.")
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/portals")
    def api_portals():
        return portals_view()

    @app.post("/api/portal-settings")
    def api_portal_settings(body: dict = Body(...)):
        slug = body.get("portal")
        if slug not in robot.SETTINGS:
            raise HTTPException(400, "This portal has no login code settings.")
        if "otp_route" in body:
            if body["otp_route"] not in {r["id"] for r in otp.ROUTES}:
                raise HTTPException(400, "Unknown code route.")
            robot.SETTINGS[slug]["otp_route"] = body["otp_route"]
        if "use_saved_login" in body:
            robot.SETTINGS[slug]["use_saved_login"] = bool(body["use_saved_login"])
        if body.get("forget_login"):
            robot.session_file(slug).unlink(missing_ok=True)
        return portals_view()

    @app.post("/api/otp")
    def api_otp(body: dict = Body(...)):
        ok = otp.give_code(str(body.get("portal", "")), str(body.get("code", "")))
        if not ok:
            raise HTTPException(400, "That is not a 6-digit code, or no login is waiting for one.")
        return {"ok": True}

    @app.get("/api/fetch")
    def api_fetch(request: Request, portals: str = ""):
        slugs = [s for s in portals.split(",") if s in mock.PORTALS] or list(mock.PORTALS)
        if not RUNNING.acquire(blocking=False):
            raise HTTPException(409, "A fetch is already running.")
        q: queue.Queue = queue.Queue()
        base = f"http://127.0.0.1:{app.state.port}"     # the robot runs on this machine

        def emit(portal, step, msg, **more):
            q.put({"portal": portal, "step": step, "msg": msg, "t": time.strftime("%H:%M:%S"), **more})

        def work():
            try:
                res = robot.run(slugs, base, emit)
                q.put({"step": "finished", **res, "data_through": STORE.latest.isoformat()})
            except Exception as e:
                q.put({"step": "finished", "ok": False, "rows_added": 0, "new_days": [],
                       "msg": f"The robot could not start: {type(e).__name__}: {str(e).splitlines()[0][:200]}"})
            finally:
                RUNNING.release()
                q.put(None)

        threading.Thread(target=work, daemon=True).start()

        def stream():
            while True:
                try:
                    ev = q.get(timeout=15)
                except queue.Empty:
                    yield ": waiting\n\n"       # keeps the connection open through a load balancer
                    continue
                if ev is None:
                    return
                yield f"data: {json.dumps(ev, default=str)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
