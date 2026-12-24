"""Lickles ops app. Run:  python server.py   then open http://localhost:8700

Four tabs and a search bar, on the client's real numbers. Every number on the
page comes from engine/. A password guards everything when LICKLES_PASSWORD is set.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
from datetime import date
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import config
import search as S
import sheets
import views as V
from engine import portal_files as PF
from store import STORE, FileRejected

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
PORT = int(os.environ.get("PORT", "8700"))
PASSWORD = config.get("LICKLES_PASSWORD")
USER = config.get("LICKLES_USER", "lickles")
LOOPBACK = ("127.0.0.1", "::1", "localhost")

app = FastAPI(title="Lickles ops")
app.state.port = PORT


@app.middleware("http")
async def guard(request: Request, call_next):
    """One shared password (HTTP Basic). The health check is open. The mock portals
    are open only to the robot, which calls them from inside this machine."""
    path = request.url.path
    robot = path.startswith("/mock/") and request.client is not None and request.client.host in LOOPBACK
    if PASSWORD and not (path == "/healthz" or robot):
        ok = False
        head = request.headers.get("authorization", "")
        if head.startswith("Basic "):
            try:
                user, _, pw = base64.b64decode(head[6:]).decode().partition(":")
                ok = secrets.compare_digest(user, USER) and secrets.compare_digest(pw, PASSWORD)
            except Exception:
                ok = False
        if not ok:
            return Response("Password needed.", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="Lickles ops"'})
    response = await call_next(request)
    if path.startswith("/api/") or path == "/":
        response.headers["Cache-Control"] = "no-store"
    elif path.endswith((".js", ".css", ".html")):
        # Revalidate each load, so a new page never runs with last version's script.
        response.headers["Cache-Control"] = "no-cache"
    return response


def checks() -> dict:
    """The formula check of the workbooks on the Sheet check tab."""
    return sheets.current()


def _date(s: str | None) -> date | None:
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        raise HTTPException(400, f"Not a date: {s}")


def _json(obj):
    return JSONResponse(json.loads(json.dumps(obj, default=str)))


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/state")
def api_state():
    st = V.state_view(STORE)
    st["dropped"] = sorted(sheets.dropped())
    t = checks()["totals"]
    st["checks"] = {**t, "differ": t["formula_checked"] - t["formula_ok"],
                    "errors": sum(1 for i in checks()["issues"] if i["level"] == "error"),
                    "warnings": sum(1 for i in checks()["issues"] if i["level"] == "warning"),
                    "decisions": len(checks()["decisions"])}
    st["examples"] = S.EXAMPLES
    return _json(st)


@app.get("/api/tracker")
def api_tracker(year: int | None = None, month: int | None = None):
    return _json(V.tracker_view(STORE, year, month))


@app.get("/api/plan")
def api_plan(target: int | None = None, case_size: int | None = None, through: str | None = None):
    if target is not None and not (1 <= target <= 50_000_000):
        raise HTTPException(400, "Target must be between 1 and 5 crore packets.")
    if case_size is not None and not (1 <= case_size <= 1000):
        raise HTTPException(400, "Case size must be between 1 and 1,000.")
    return _json(V.plan_view(STORE, target, case_size, _date(through)))


@app.get("/api/surge")
def api_surge(air: str | None = None, multiple: float | None = None, days: int | None = None):
    """The air date surge planner on the Plan tab."""
    from engine.surge import SurgeError
    try:
        return _json(V.surge_view(STORE, _date(air), multiple, days))
    except SurgeError as e:
        raise HTTPException(400, str(e))


@app.post("/api/materials")
def api_materials(body: dict = Body(default={})):
    mode = body.get("mode", "plan")
    if mode not in ("plan", "custom"):
        raise HTTPException(400, "mode must be plan or custom")
    packets = body.get("packets") or {}
    for k, v in packets.items():
        if v is not None and (not isinstance(v, (int, float)) or v < 0 or v > 50_000_000):
            raise HTTPException(400, f"Packet count for {k} is out of range.")
    stock = body.get("stock") or {}
    for k, v in stock.items():
        if v is not None and (not isinstance(v, (int, float)) or v < 0):
            raise HTTPException(400, f"Stock for {k} must be zero or more.")
    return _json(V.materials_view(STORE, mode=mode, packets=packets, target=body.get("target"),
                                  through=_date(body.get("through")),
                                  apply_loss=bool(body.get("apply_loss", True)), stock=stock))


@app.get("/api/checks")
def api_checks(request: Request):
    return _json({**checks(), "saves_to_desktop": _desktop(request) is not None})


@app.post("/api/sheets/upload")
async def api_sheets_upload(request: Request, name: str = "workbook.xlsx"):
    """One workbook dropped on the Sheet check tab. It is checked by /api/sheets/check."""
    data = await request.body()
    try:
        return _json({"ok": True, **sheets.add(Path(name).name[:200], data)})
    except sheets.SheetError as e:
        raise HTTPException(400, str(e))


@app.post("/api/sheets/check")
def api_sheets_check():
    try:
        return _json({"ok": True, **sheets.check_pending()})
    except sheets.SheetError as e:
        raise HTTPException(400, str(e))


@app.post("/api/sheets/reset")
def api_sheets_reset():
    try:
        return _json({"ok": True, "app": sheets.reset()})
    except sheets.SheetError as e:
        raise HTTPException(400, str(e))


def _desktop(request: Request) -> Path | None:
    """Save straight to the Desktop only when the page is open on the machine running the app."""
    desk = Path.home() / "Desktop"
    local = request.client is not None and request.client.host in LOOPBACK
    if local and desk.is_dir() and not config.get("LICKLES_NO_DESKTOP"):
        return desk
    return None


@app.post("/api/sheets/fix")
def api_sheets_fix(request: Request):
    try:
        return _json({"ok": True, **sheets.fix(_desktop(request))})
    except sheets.SheetError as e:
        raise HTTPException(400, str(e))


@app.get("/api/sheets/fixed.zip")
def api_sheets_zip():
    z = sheets.fixed_zip()
    if z is None:
        raise HTTPException(404, "Nothing has been fixed yet.")
    return FileResponse(z, media_type="application/zip", filename=z.name)


@app.get("/api/search")
def api_search(q: str = ""):
    model = None
    try:
        import ask_model
        model = ask_model.pick if ask_model.enabled() else None
    except Exception:
        model = None
    return _json(S.answer(q[:300], STORE, model))


@app.post("/api/upload")
async def api_upload(request: Request, name: str = "upload.csv"):
    """Fallback for the robot: a Blinkit sales, Stock on Hand or PO file dropped on the page."""
    data = await request.body()
    if len(data) > 20_000_000:
        raise HTTPException(413, "File is larger than 20 MB.")
    try:
        df = PF.read_table(data, name)
    except Exception as e:
        raise HTTPException(400, f"The file could not be opened: {e}")
    try:
        batch = STORE.add_file(df, source="Upload", filename=name)
    except FileRejected as e:
        return _json({"ok": False, "rejected": str(e)})
    return _json({"ok": True, "batch": batch})


@app.get("/api/portal-data")
def api_portal_data():
    return _json(V.portal_view(STORE))


@app.post("/api/reset")
def api_reset():
    STORE.reset()
    if portal_routes is not None:
        portal_routes.reset()
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


try:
    import portal_routes  # mock portals, the robot and the code box
    portal_routes.attach(app)
except ModuleNotFoundError as e:      # for example Playwright not installed
    portal_routes = None
    print(f"Portal fetch is off: {e}")

app.mount("/", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    import uvicorn
    sheets.restore()      # run on the workbooks dropped on the Sheet check tab, if any
    checks()
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=PORT, log_level="warning")
