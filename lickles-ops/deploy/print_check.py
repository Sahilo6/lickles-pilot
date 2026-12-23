"""Prints the app's Formula check page to for-client/Lickles_Formula_Check.pdf.

    .venv/bin/python deploy/print_check.py http://localhost:8700 [password]

The PDF holds the client's real numbers, so git ignores it.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8700"
pw = sys.argv[2] if len(sys.argv) > 2 else ""
out = Path(__file__).resolve().parent.parent.parent / "for-client" / "Lickles_Formula_Check.pdf"
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(http_credentials={"username": "lickles", "password": pw} if pw else None)
    page = ctx.new_page()
    page.goto(base + "/#checks")
    page.wait_for_selector("text=Tab by tab")
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    page.wait_for_timeout(600)
    page.emulate_media(media="print")
    page.pdf(path=str(out), format="A4", print_background=True,
             margin={"top": "14mm", "bottom": "14mm", "left": "12mm", "right": "12mm"})
    b.close()
print(out)
