"""Press drafts for Lickles: load the facts and drafts, fill them in, write them out.

Run:
  .venv/bin/python press.py facts               what Lickles still has to confirm in facts.md
  .venv/bin/python press.py preview [NAME ...]  out/NAME.preview.html with every blank fact marked
  .venv/bin/python press.py render [NAME ...]   out/NAME.txt and out/NAME.html, ready to paste
  .venv/bin/python press.py outlets [TYPE]      the outlet list, by type

Nothing here sends anything. A person at Lickles pastes each draft into their
own email or LinkedIn and sends it.

Files:
  facts.md       the only source of facts: front matter that Lickles confirms in writing
  drafts/*.md    one draft each: front matter (kind, stage, subject) and a markdown body
  outlets.csv    where each outlet takes stories, and what has been sent

A draft never types a fact. It writes {{company.city}} or {{founders.0.name}}, and
the value comes from facts.md when the draft is rendered.
"""
from __future__ import annotations

import copy
import csv
import html
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
BLOG_DIR = HERE.parent / "lickles-blog"
FACTS_FILE = HERE / "facts.md"
DRAFTS_DIR = HERE / "drafts"
OUT_DIR = HERE / "out"
OUTLETS_FILE = HERE / "outlets.csv"

# The blog tool already reads front matter and holds the banned claims list.
# Use it rather than keep a second copy.
if str(BLOG_DIR) not in sys.path:
    sys.path.append(str(BLOG_DIR))
import blog as blogtools  # noqa: E402  (lickles-blog/blog.py)

BRAND_FILE = BLOG_DIR / "brand.md"

KINDS = ("kit", "release", "pitch", "listicle", "social")
STAGES = ("any", "pre-air", "post-air")
OUTLET_COLUMNS = ["outlet", "type", "section", "route", "route_source", "angle", "send_at",
                  "status", "coverage_url", "notes"]
OUTLET_TYPES = ("startup", "trade", "food", "shark-tank", "regional", "listicle")
OUTLET_STATUSES = ("to-check", "ready", "sent", "replied", "covered", "declined")

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")
MISSING = object()


@dataclass
class Draft:
    name: str
    meta: dict
    body: str
    path: Path

    @property
    def kind(self) -> str:
        return str(self.meta.get("kind") or "")

    @property
    def stage(self) -> str:
        return str(self.meta.get("stage") or "")

    @property
    def subject(self) -> str:
        return str(self.meta.get("subject") or "").strip()

    @property
    def raw_text(self) -> str:
        """Everything a reader will see, before facts are filled in."""
        return "\n".join(x for x in (self.subject, str(self.meta.get("title") or ""), self.body) if x)


# ---- Loading ----

def load_facts(path: Path | None = None) -> dict:
    meta, _ = blogtools.split_front_matter((path or FACTS_FILE).read_text(encoding="utf-8"))
    return meta


def load_brand(path: Path | None = None) -> dict:
    return blogtools.load_brand(path or BRAND_FILE)


def load_draft(path: Path) -> Draft:
    meta, body = blogtools.split_front_matter(path.read_text(encoding="utf-8"))
    return Draft(name=path.stem, meta=meta, body=body, path=path)


def load_drafts(folder: Path | None = None) -> dict[str, Draft]:
    return {p.stem: load_draft(p) for p in sorted((folder or DRAFTS_DIR).glob("*.md"))}


def load_outlets(path: Path | None = None) -> list[dict]:
    path = path or OUTLETS_FILE
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [{c: (row.get(c) or "").strip() for c in OUTLET_COLUMNS} for row in csv.DictReader(f)
                if (row.get("outlet") or "").strip()]


# ---- Facts ----

def lookup(facts: dict, key: str):
    """The value at a dotted key such as founders.0.name, or MISSING if there is no such key."""
    cur = facts
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return MISSING
    return cur


def as_text(value) -> str:
    """A fact as it reads in a sentence. A number entry gives its value; a list reads 'A, B and C'."""
    if isinstance(value, dict):
        return as_text(value.get("value")) if "value" in value else ""
    if isinstance(value, list):
        items = [as_text(v) for v in value if as_text(v)]
        return items[0] if len(items) == 1 else (", ".join(items[:-1]) + " and " + items[-1] if items else "")
    if value is None or isinstance(value, bool):
        return ""
    return str(value).strip()


def is_leaf(value) -> bool:
    return not isinstance(value, dict) or "value" in value


def placeholders(text: str) -> list[str]:
    seen: list[str] = []
    for key in PLACEHOLDER_RE.findall(text):
        if key not in seen:
            seen.append(key)
    return seen


def blank_facts(facts: dict, prefix: str = "") -> list[str]:
    """Every fact key that is still empty, in file order."""
    out: list[str] = []
    if isinstance(facts, dict) and prefix and "value" in facts:      # a numbers entry
        if not as_text(facts.get("value")):
            out.append(prefix.rstrip("."))
        if not as_text(facts.get("what")):
            out.append(prefix + "what")
    elif isinstance(facts, dict):
        for k, v in facts.items():
            out += blank_facts(v, f"{prefix}{k}.")
    elif isinstance(facts, list) and facts and all(isinstance(v, dict) for v in facts):
        for i, v in enumerate(facts):
            out += blank_facts(v, f"{prefix}{i}.")
    elif not isinstance(facts, bool) and not as_text(facts):
        out.append(prefix.rstrip("."))
    return out


def fact_strings(facts) -> list[str]:
    """Every string value in facts.md, for the claims check and the list of allowed numbers."""
    if isinstance(facts, dict):
        return [s for v in facts.values() for s in fact_strings(v)]
    if isinstance(facts, list):
        return [s for v in facts for s in fact_strings(v)]
    if facts is None or isinstance(facts, bool):
        return []
    return [str(facts)]


def number_stage(facts: dict, key: str) -> str:
    """'post-air' for a figure Lickles allows only after the episode, else 'any'."""
    if not key.startswith("numbers."):
        return "post-air" if key in POST_AIR_FACTS else "any"
    entry = lookup(facts, ".".join(key.split(".")[:2]))
    if isinstance(entry, dict):
        return str(entry.get("stage") or "post-air")
    return "post-air"


# Facts that only exist once the episode has aired.
POST_AIR_FACTS = {"shark_tank.outcome", "shark_tank.sharks_in_deal", "quotes.founder_post_air",
                  "quotes.founder_t30"}


def allowed_fact_strings(facts: dict, stage: str) -> list[str]:
    """Fact values a draft of this stage may draw numbers from."""
    if stage == "post-air":
        return fact_strings(facts)
    trimmed = copy.deepcopy(facts)
    for key in POST_AIR_FACTS:
        group, _, field = key.partition(".")
        if isinstance(trimmed.get(group), dict):
            trimmed[group].pop(field, None)
    trimmed["numbers"] = {k: v for k, v in (facts.get("numbers") or {}).items()
                          if isinstance(v, dict) and str(v.get("stage") or "post-air") != "post-air"}
    return fact_strings(trimmed)


# ---- Filling ----

class FillError(Exception):
    """A draft uses a fact that is unknown or still blank."""


def fill(text: str, facts: dict, mark_blanks: bool = False) -> str:
    missing: list[str] = []

    def sub(m: re.Match) -> str:
        key = m.group(1)
        value = lookup(facts, key)
        text_value = "" if value is MISSING or not is_leaf(value) else as_text(value)
        if text_value:
            return text_value
        if mark_blanks:
            return f"\u27e6fill: {key}\u27e7"
        missing.append(key)
        return m.group(0)

    out = PLACEHOLDER_RE.sub(sub, text)
    if missing:
        raise FillError("blank or unknown facts: " + ", ".join(dict.fromkeys(missing)))
    return out


# ---- Output ----

def to_plain(md: str) -> str:
    """Markdown as it should look pasted into an email: no marks, links as 'text (url)'."""
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"\1 (\2)", md)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def to_html(md: str, title: str) -> str:
    body = markdown.markdown(md, extensions=["tables", "sane_lists", "nl2br"])
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title>"
            "<style>body{font-family:-apple-system,Arial,sans-serif;max-width:680px;margin:32px auto;"
            "padding:0 16px;line-height:1.55;color:#1b1b1b}h2{color:#17352B}"
            ".subj{background:#EEF3EF;padding:8px 12px;border-radius:6px}"
            ".blank{background:#FFE8A3;padding:0 3px;border-radius:3px}</style></head>"
            f"<body>{body}</body></html>")


def heading(d: Draft) -> str:
    return str(d.meta.get("title") or d.name)


def rendered(d: Draft, facts: dict, mark_blanks: bool = False) -> tuple[str, str]:
    """The filled subject (may be empty) and body."""
    return fill(d.subject, facts, mark_blanks), fill(d.body, facts, mark_blanks)


def write_outputs(d: Draft, facts: dict, out_dir: Path | None = None) -> list[Path]:
    out_dir = out_dir or OUT_DIR
    out_dir.mkdir(exist_ok=True)
    subject, body = rendered(d, facts)
    head = f"Subject: {subject}\n\n" if subject else ""
    txt = out_dir / f"{d.name}.txt"
    txt.write_text(head + to_plain(body), encoding="utf-8")
    page = out_dir / f"{d.name}.html"
    subj_html = f"<p class='subj'><b>Subject:</b> {html.escape(subject)}</p>\n\n" if subject else ""
    page.write_text(to_html(subj_html + body, heading(d)), encoding="utf-8")
    return [txt, page]


def write_preview(d: Draft, facts: dict, out_dir: Path | None = None) -> Path:
    out_dir = out_dir or OUT_DIR
    out_dir.mkdir(exist_ok=True)
    subject, body = rendered(d, facts, mark_blanks=True)
    subj = f"<p class='subj'><b>Subject:</b> {html.escape(subject)}</p>\n\n" if subject else ""
    note = (f"<p><i>Preview of <b>{d.name}</b> ({d.kind}, {d.stage}). Yellow marks are facts "
            "Lickles has not confirmed yet. Do not send a preview.</i></p>\n\n")
    page_html = to_html(note + subj + body, heading(d) + " (preview)")
    page_html = re.sub("\u27e6fill: ([A-Za-z0-9_.]+)\u27e7", r"<span class='blank'>[\1]</span>", page_html)
    path = out_dir / f"{d.name}.preview.html"
    path.write_text(page_html, encoding="utf-8")
    return path


# ---- Commands ----

def cmd_facts() -> int:
    facts = load_facts()
    blanks = blank_facts(facts)
    drafts = load_drafts()
    used = {k for d in drafts.values() for k in placeholders(d.raw_text)}
    if any(d.stage == "pre-air" for d in drafts.values()):
        used.add("shark_tank.can_announce_before_air")
    if not blanks:
        print("Every fact in facts.md is filled.")
        return 0
    print(f"{len(blanks)} facts still blank in facts.md. Those the drafts use are marked *.\n")
    for key in blanks:
        print(f"  {'*' if key in used else ' '} {key}")
    return 0


def cmd_preview(names: list[str]) -> int:
    facts, drafts = load_facts(), load_drafts()
    for name in names or list(drafts):
        if name not in drafts:
            print(f"no draft called {name}")
            return 1
        print("wrote", write_preview(drafts[name], facts))
    return 0


def cmd_render(names: list[str]) -> int:
    import check

    facts, drafts, brand = load_facts(), load_drafts(), load_brand()
    bad = 0
    for name in names or list(drafts):
        if name not in drafts:
            print(f"no draft called {name}")
            bad += 1
            continue
        problems = check.check_draft(drafts[name], facts, brand)
        if problems:
            bad += 1
            print(f"NOT RENDERED {name}: run check.py {name} to see why")
            continue
        for p in write_outputs(drafts[name], facts):
            print("wrote", p)
    return 1 if bad else 0


def cmd_outlets(kind: str | None) -> int:
    rows = [r for r in load_outlets() if not kind or r["type"] == kind]
    for t in OUTLET_TYPES:
        group = [r for r in rows if r["type"] == t]
        if not group:
            continue
        print(f"\n{t}")
        for r in group:
            print(f"  [{r['status']:<8}] {r['outlet']:<34} {r['send_at']:<9} {r['route'] or '(route to find)'}")
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "facts":
        return cmd_facts()
    if cmd == "preview":
        return cmd_preview(rest)
    if cmd == "render":
        return cmd_render(rest)
    if cmd == "outlets":
        return cmd_outlets(rest[0] if rest else None)
    print(f"unknown command {cmd}\n")
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
