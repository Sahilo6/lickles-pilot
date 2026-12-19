"""Render the reading material as PDFs.

    python3 pdfs.py            # writes ../../Lickles_Call_Prep.pdf and ../../Lickles_Demo_Script.pdf

Markdown -> styled HTML -> headless Chrome print. {{diagram}} becomes an inline
SVG of the architecture, {{pagebreak}} forces a new page.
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

DOCS = [
    ("call-prep.md", "Lickles_Call_Prep.pdf"),
    ("demo-script.md", "Lickles_Demo_Script.pdf"),
    ("cost-optimisation.md", "Lickles_Cost_Optimisation_Research.pdf"),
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
.diagram { margin: 10px 0 12px; break-inside: avoid; }
h2 + p strong:first-child { color: #17352B; }
"""

DIAGRAM = """
<div class="diagram"><svg viewBox="0 0 700 250" width="100%" xmlns="http://www.w3.org/2000/svg"
 font-family="-apple-system, Helvetica Neue, Arial, sans-serif" font-size="11.5">
<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
<path d="M0,0 L8,4 L0,8 z" fill="#66756E"/></marker></defs>
<g fill="#EEF3EF">
 <rect x="0" y="10" width="120" height="66" rx="8"/><rect x="0" y="92" width="120" height="66" rx="8"/>
 <rect x="0" y="174" width="120" height="66" rx="8"/>
 <rect x="580" y="10" width="120" height="66" rx="8"/><rect x="580" y="92" width="120" height="66" rx="8"/>
 <rect x="580" y="174" width="120" height="66" rx="8"/>
</g>
<rect x="150" y="10" width="115" height="230" rx="8" fill="#2F7D5B"/>
<rect x="295" y="10" width="115" height="230" rx="8" fill="#17352B"/>
<rect x="440" y="10" width="115" height="230" rx="8" fill="#E0482B"/>
<g fill="#17352B" text-anchor="middle">
 <text x="60" y="40">Portal exports</text><text x="60" y="56" font-size="9.5" fill="#66756E">Blinkit, Instamart, Zepto,</text>
 <text x="60" y="68" font-size="9.5" fill="#66756E">Flipkart Minutes, BB Now</text>
 <text x="60" y="122">Warehouse stock</text><text x="60" y="138">and batches</text>
 <text x="60" y="211">POs and invoices</text>
 <text x="640" y="47">Google Sheet</text>
 <text x="640" y="122">Morning message</text><text x="640" y="138" font-size="9.5" fill="#66756E">email or WhatsApp</text>
 <text x="640" y="204">Ask questions</text><text x="640" y="220" font-size="9.5" fill="#66756E">(later phase)</text>
</g>
<g fill="#ffffff" text-anchor="middle">
 <text x="207" y="110" font-weight="600">Check, clean,</text><text x="207" y="126" font-weight="600">combine</text>
 <text x="207" y="150" font-size="10">one code</text><text x="207" y="163" font-size="10">per product</text>
 <text x="352" y="118" font-weight="600">Database</text>
 <text x="352" y="142" font-size="10">your data,</text><text x="352" y="155" font-size="10">your account</text>
 <text x="497" y="110" font-weight="600">Forecast</text><text x="497" y="126" font-weight="600">and rules</text>
 <text x="497" y="150" font-size="10">alerts and</text><text x="497" y="163" font-size="10">production plan</text>
</g>
<g stroke="#66756E" stroke-width="2" marker-end="url(#a)">
 <line x1="122" y1="43" x2="146" y2="80"/><line x1="122" y1="125" x2="146" y2="125"/>
 <line x1="122" y1="207" x2="146" y2="170"/>
 <line x1="267" y1="125" x2="291" y2="125"/><line x1="412" y1="125" x2="436" y2="125"/>
 <line x1="557" y1="80" x2="576" y2="43"/><line x1="557" y1="125" x2="576" y2="125"/>
 <line x1="557" y1="170" x2="576" y2="207"/>
</g></svg></div>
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


def render(md_name: str, pdf_name: str) -> Path:
    text = (SRC / md_name).read_text()
    text = text.replace("{{diagram}}", DIAGRAM).replace("{{pagebreak}}", '<div class="pb"></div>')
    text = _loosen_lists(text)
    # Section rules in the markdown read as clutter in print; headings carry the structure.
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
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
    for md_name, pdf_name in DOCS:
        print("wrote", render(md_name, pdf_name))
