"""Render the reading material as PDFs.

    python3 pdfs.py            # writes every PDF below into call/, for-client/ and reference/

Markdown -> styled HTML -> headless Chrome print. {{pagebreak}} forces a new page.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import markdown

HERE = Path(__file__).parent
SRC = HERE.parent
OUT = SRC.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Tighter print for the two documents whose first page must stand alone.
COMPACT = """
@page { margin: 11mm 13mm; }
body { font-size: 9.3pt; line-height: 1.36; }
h1 { font-size: 18pt; } h2 { font-size: 12.5pt; margin: 11px 0 5px; }
p { margin: 3px 0 5px; } ul, ol { margin: 2px 0 5px; } li { margin: 1px 0; }
table { font-size: 8.9pt; margin: 5px 0 7px; } th, td { padding: 3px 6px; }
"""

DOCS = [
    ("call-prep.md", "call/Lickles_Call_Prep.pdf", COMPACT),
    ("deck-script.md", "call/Lickles_Deck_Script.pdf", ""),
    ("demo-script.md", "call/Lickles_Demo_Script.pdf", ""),
    ("pilot-note.md", "for-client/Lickles_Pilot_Note_DRAFT.pdf", COMPACT),
    ("shark-tank-plan.md", "for-client/Lickles_Shark_Tank_Plan.pdf", ""),
    ("cost-optimisation.md", "reference/Lickles_Cost_Optimisation_Research.pdf", ""),
]

CSS = """
@page { size: A4; margin: 14mm 15mm 14mm 15mm; }
* { box-sizing: border-box; }
body { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; font-size: 10.2pt; line-height: 1.45;
       color: #1b1b1b; }
h1 { font-size: 22pt; color: #17352B; margin: 0 0 6px; letter-spacing: -0.3px; }
h1 + p { color: #4d5a54; margin-top: 2px; }
h2 { font-size: 14.5pt; color: #17352B; margin: 20px 0 8px; padding-top: 4px; break-after: avoid; }
h3 { font-size: 11.5pt; color: #E0482B; margin: 14px 0 4px; break-after: avoid; }
p { margin: 5px 0 7px; }
ul, ol { margin: 4px 0 8px; padding-left: 22px; }
li { margin: 2px 0; }
li > p { margin: 2px 0; }
strong { color: #111; }
hr { border: 0; height: 0; margin: 14px 0; }
code { font-family: Menlo, Consolas, monospace; font-size: 9pt; background: #EEF3EF; padding: 1px 4px;
       border-radius: 3px; }
pre { background: #17352B; color: #f4f7f5; padding: 10px 12px; border-radius: 6px; font-size: 8.8pt;
      line-height: 1.45; white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; color: inherit; padding: 0; font-size: inherit; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 10px; font-size: 9.6pt; break-inside: avoid; }
th { background: #17352B; color: #fff; text-align: left; padding: 6px 8px; font-weight: 600; }
td { padding: 5px 8px; border-bottom: 1px solid #dfe7e2; vertical-align: top; }
tr:nth-child(even) td { background: #f6f9f7; }
a { color: #2F7D5B; text-decoration: none; word-break: break-all; }
blockquote { margin: 8px 0; padding: 8px 12px; background: #EEF3EF; border-radius: 6px; }
.pb { break-after: page; }
p:has(+ pre) { break-after: avoid; }
h2 + p strong:first-child { color: #17352B; }
"""



LIST_ITEM = re.compile(r"^\s*([-*]|\d+\.) ")


def _loosen_lists(text: str) -> str:
    """Python-Markdown wants a blank line before a list and 4-space nesting;
    GitHub-style markdown doesn't. Add both so the source can stay GitHub-style."""
    out, in_code = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
        if not in_code:
            if re.match(r"^ {2}(?! )([-*]|\d+\.) ", line):
                line = "  " + line
            prev = out[-1] if out else ""
            if LIST_ITEM.match(line) and prev.strip() and not LIST_ITEM.match(prev) \
                    and not prev.startswith(" ") and not prev.startswith("|"):
                out.append("")
        out.append(line)
    return "\n".join(out)


def render(md_name: str, pdf_name: str, extra_css: str = "") -> Path:
    text = (SRC / md_name).read_text()
    text = text.replace("{{pagebreak}}", '<div class="pb"></div>')
    text = _loosen_lists(text)
    # Section rules in the markdown read as clutter in print; headings carry the structure.
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}{extra_css}</style></head><body>{body}</body></html>"
    out = OUT / pdf_name
    with tempfile.TemporaryDirectory() as d:
        page = Path(d) / "doc.html"
        page.write_text(html)
        subprocess.run(
            [CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
             f"--print-to-pdf={out}", page.as_uri()],
            check=True, capture_output=True,
        )
    return out


if __name__ == "__main__":
    for md_name, pdf_name, extra_css in DOCS:
        print("wrote", render(md_name, pdf_name, extra_css))
