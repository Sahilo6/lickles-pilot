"""Keeps track of every post: when it was written, whether it passes the checks,
and where it has gone (Blogger, WordPress, Medium, LinkedIn, Substack, the demo blog).

Two files, both safe for git (no secrets, no client data):
  tracker.csv   one row per post per place: state, id there, link, first and last date
  TRACKER.md    the readable page, rebuilt from tracker.csv, topics.csv and posts/

Blogger's state comes from topics.csv (blogger.py writes it there). Every other
place is recorded in tracker.csv by publish.py.

Run:  .venv/bin/python track.py      rebuild TRACKER.md and print the summary
"""
from __future__ import annotations

import csv
import datetime as dt
import sys
from pathlib import Path

import blog
import check

HERE = Path(__file__).resolve().parent
LEDGER_FILE = HERE / "tracker.csv"
TRACKER_FILE = HERE / "TRACKER.md"

COLUMNS = ["slug", "platform", "state", "remote_id", "url", "first_date", "last_date", "note"]
# "written" is the post file itself; the rest are places it can go.
PLATFORMS = ("written", "blogger", "wordpress", "medium", "linkedin", "substack", "demo")
STATES = ("written", "exported", "draft", "live", "removed")
SHOWN = [("blogger", "Blogger"), ("wordpress", "WordPress"), ("medium", "Medium"),
         ("linkedin", "LinkedIn"), ("substack", "Substack"), ("demo", "Demo blog")]


def today() -> str:
    return dt.date.today().isoformat()


def load_ledger(path: Path | None = None) -> list[dict]:
    path = path or LEDGER_FILE
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [{c: (r.get(c) or "").strip() for c in COLUMNS} for r in csv.DictReader(f) if r.get("slug")]


def save_ledger(rows: list[dict], path: Path | None = None) -> None:
    path = path or LEDGER_FILE
    rows = sorted(rows, key=lambda r: (r["slug"], PLATFORMS.index(r["platform"]) if r["platform"] in PLATFORMS else 99))
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLUMNS})
    tmp.replace(path)


def find(rows: list[dict], slug: str, platform: str) -> dict | None:
    return next((r for r in rows if r["slug"] == slug and r["platform"] == platform), None)


def upsert(rows: list[dict], slug: str, platform: str, state: str, remote_id: str | None = None,
           url: str | None = None, note: str | None = None, on: str | None = None) -> dict:
    """Add or update the row for (slug, platform). Empty or None fields keep what was there."""
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform '{platform}'; use one of {', '.join(PLATFORMS)}")
    if state not in STATES:
        raise ValueError(f"unknown state '{state}'; use one of {', '.join(STATES)}")
    on = on or today()
    row = find(rows, slug, platform)
    if row is None:
        row = {c: "" for c in COLUMNS} | {"slug": slug, "platform": platform, "first_date": on}
        rows.append(row)
    row["state"] = state
    row["last_date"] = on
    for key, val in (("remote_id", remote_id), ("url", url), ("note", note)):
        if val:
            row[key] = val
    return row


def record(slug: str, platform: str, state: str, **fields) -> dict:
    rows = load_ledger()
    row = upsert(rows, slug, platform, state, **fields)
    save_ledger(rows)
    return row


def _born(path: Path) -> str:
    st = path.stat()
    ts = getattr(st, "st_birthtime", None) or st.st_mtime
    return dt.date.fromtimestamp(ts).isoformat()


def sync_written(rows: list[dict], posts: dict[str, blog.Post]) -> None:
    """Give every post file a 'written' row, dated the day the file was made."""
    for slug, post in posts.items():
        if find(rows, slug, "written") is None:
            on = _born(post.path) if post.path.exists() else today()
            upsert(rows, slug, "written", "written", on=on)


def check_state(problems: list[str]) -> str:
    if not problems:
        return "ready"
    if all("has no url in brand.md yet" in p for p in problems):
        return "ready, needs product links"
    return f"fails ({len(problems)})"


def _cell(state: str, url: str = "") -> str:
    if not state:
        return "-"
    return f"[{state}]({url})" if url and state == "live" else state


def _blogger_state(row: dict) -> tuple[str, str]:
    if not row.get("blogger_id"):
        return "", ""
    return ("live" if row.get("status") == "live" else "draft"), row.get("url", "")


def build(brand: dict, posts: dict[str, blog.Post], topics: dict[str, dict], rows: list[dict],
          on: str | None = None) -> str:
    on = on or today()
    results = check.check_all(brand, posts, topics) if posts else {}
    written = sorted(posts, key=lambda s: ((find(rows, s, "written") or {}).get("first_date", ""), s))

    live_anywhere = 0
    drafts_anywhere = 0
    lines = []
    for slug in written:
        post, top = posts[slug], topics.get(slug, {})
        cells = []
        states = []
        for key, _ in SHOWN:
            if key == "blogger":
                state, url = _blogger_state(top)
            else:
                r = find(rows, slug, key) or {}
                state, url = r.get("state", ""), r.get("url", "")
            states.append((key, state))
            cells.append(_cell(state, url))
        real = [s for k, s in states if k != "demo"]
        live_anywhere += any(s == "live" for s in real)
        drafts_anywhere += any(s in ("draft", "exported") for s in real) and not any(s == "live" for s in real)
        date = (find(rows, slug, "written") or {}).get("first_date", "")
        title = str(post.meta.get("title", slug)).replace("|", "/")
        lines.append(f"| {title} | {top.get('pillar', '') or '-'} | {date} | "
                     f"{check_state(results.get(slug, []))} | " + " | ".join(cells) + " |")

    ideas = [r for r in topics.values() if r.get("status") == "idea"]
    by_pillar: dict[str, list[dict]] = {}
    for r in ideas:
        by_pillar.setdefault(r.get("pillar") or "Other", []).append(r)

    out = [
        "# Lickles blog tracker",
        "",
        f"Rebuilt by `track.py` on {on}. Do not edit by hand: edit `topics.csv` or run `publish.py mark`.",
        "",
        f"- **Written:** {len(posts)} posts",
        f"- **Sent as drafts, not live yet:** {drafts_anywhere} (real platforms; the demo blog is not counted)",
        f"- **Live somewhere:** {live_anywhere}",
        f"- **Ideas not written yet:** {len(ideas)}",
        "",
        "## Posts",
        "",
        "Draft means it is waiting in that platform for a person at Lickles to read and publish. "
        "Exported means a copy-ready file was made but nobody has marked it as pasted in yet.",
        "",
        "| Post | Pillar | Written | Check | " + " | ".join(n for _, n in SHOWN) + " |",
        "|---|---|---|---|" + "---|" * len(SHOWN),
        *lines,
        "",
        "## Ideas still to write, by pillar",
        "",
    ]
    for pillar in sorted(by_pillar):
        out.append(f"**{pillar}**")
        out.append("")
        for r in by_pillar[pillar]:
            extra = [r["season"]] if r.get("season") and r["season"] != "all year" else []
            if "waits on lickles" in r.get("notes", "").lower():
                extra.append("waits on Lickles")
            out.append(f"- {r['target_phrase']}" + (f" ({'; '.join(extra)})" if extra else ""))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def write(on: str | None = None) -> dict:
    """Sync the ledger with posts/, rebuild TRACKER.md, return a short summary."""
    brand, posts, topics = blog.load_brand(), blog.load_posts(), blog.load_topics()
    rows = load_ledger()
    sync_written(rows, posts)
    save_ledger(rows)
    text = build(brand, posts, topics, rows, on)
    TRACKER_FILE.write_text(text, encoding="utf-8")
    return {"posts": len(posts), "ideas": sum(r.get("status") == "idea" for r in topics.values()),
            "file": str(TRACKER_FILE)}


def main(argv: list[str]) -> int:
    s = write()
    print(f"{s['posts']} posts written, {s['ideas']} ideas left. Wrote {s['file']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
