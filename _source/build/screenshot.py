"""Captures build/today.png (the app's Today screen after a fetch) for slide 4 of the deck.
Needs the demo app running (python3 server.py in lickles-demo). Resets the demo state when done."""
import json, urllib.request, urllib.parse, pathlib
from playwright.sync_api import sync_playwright

U = "http://localhost:8600"
OUT = str(pathlib.Path(__file__).with_name("today.png"))


def post(p):
    urllib.request.urlopen(urllib.request.Request(U + p, data=b"{}", method="POST",
                                                  headers={"Content-Type": "application/json"}), timeout=60)


post("/api/reset")
s = json.load(urllib.request.urlopen(U + "/api/state"))
q = urllib.parse.urlencode({"start": "2026-12-18", "end": "2026-12-18", "portals": ",".join(s["platforms"]), "show": 0})
with urllib.request.urlopen(f"{U}/api/fetch?{q}", timeout=300) as r:
    for line in r:
        if b'"done"' in line:
            break

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    pg.goto(U + "/#today")
    pg.wait_for_timeout(3000)
    pg.evaluate("document.querySelector('#toast').remove()")
    # the money panel down to the end of the second alert
    r = pg.evaluate("""(() => { const p = document.querySelector('.grid-main > .panel').getBoundingClientRect();
      const a = document.querySelectorAll('#today-alerts .alert')[1].getBoundingClientRect();
      return {x: p.left, y: p.top + scrollY, w: p.width, h: a.bottom - p.top}; })()""")
    pg.screenshot(path=OUT, clip={"x": r["x"] - 12, "y": r["y"] - 12, "width": r["w"] + 24, "height": r["h"] + 16})
    b.close()
post("/api/reset")
print("saved", OUT)
