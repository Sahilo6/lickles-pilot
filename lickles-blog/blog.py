"""Loads the blog's files and turns a post into the HTML that goes to Blogger.

Shared by check.py (the rules), blogger.py (the push) and test_blog.py.
No network and no Google libraries here.

Files:
  brand.md      front matter: products, allowed links, banned words, nutrition words
  topics.csv    the keyword plan, one row per post, its pillar, and what Blogger said back
  posts/*.md    one post each: front matter plus a markdown body

Links inside a post:
  [text](product:KEY)   a Lickles product; the url comes from brand.md
  [text](post:SLUG)     an earlier post; the url comes from topics.csv once it is live
"""
from __future__ import annotations

import csv
import html
import json
import re
from dataclasses import dataclass
from pathlib import Path

import markdown
import yaml

HERE = Path(__file__).resolve().parent
BRAND_FILE = HERE / "brand.md"
POSTS_DIR = HERE / "posts"
TOPICS_FILE = HERE / "topics.csv"

TOPIC_COLUMNS = ["slug", "target_phrase", "intent", "product_to_link", "season",
                 "status", "blogger_id", "url", "notes", "pillar"]
STATUSES = ("idea", "drafted", "pushed", "live")
FAQ_HEADING = "Questions people ask"

LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
FRONT_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", re.S)


class RenderError(Exception):
    """A post cannot be turned into HTML yet (for example it links to a post that is not live)."""


@dataclass
class Post:
    slug: str
    meta: dict
    body: str
    path: Path

    @property
    def faq(self) -> list[dict]:
        return self.meta.get("faq") or []


def split_front_matter(text: str) -> tuple[dict, str]:
    m = FRONT_RE.match(text)
    if not m:
        raise ValueError("the file must start with front matter between two --- lines")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError("the front matter must be a set of name: value lines")
    return meta, text[m.end():].lstrip("\n")


def load_brand(path: Path | None = None) -> dict:
    meta, _ = split_front_matter((path or BRAND_FILE).read_text(encoding="utf-8"))
    meta.setdefault("products", {})
    meta.setdefault("allowed_links", [])
    meta.setdefault("banned", [])
    meta.setdefault("nutrition_words", [])
    return meta


def load_post(path: Path) -> Post:
    meta, body = split_front_matter(path.read_text(encoding="utf-8"))
    return Post(slug=path.stem, meta=meta, body=body, path=path)


def load_posts(folder: Path | None = None) -> dict[str, Post]:
    return {p.stem: load_post(p) for p in sorted((folder or POSTS_DIR).glob("*.md"))}


def load_topics(path: Path | None = None) -> dict[str, dict]:
    path = path or TOPICS_FILE
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        rows = {}
        for row in csv.DictReader(f):
            row = {c: (row.get(c) or "").strip() for c in TOPIC_COLUMNS}
            if row["slug"]:
                rows[row["slug"]] = row
        return rows


def save_topics(rows: dict[str, dict], path: Path | None = None) -> None:
    path = path or TOPICS_FILE
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=TOPIC_COLUMNS)
        w.writeheader()
        for row in rows.values():
            w.writerow({c: row.get(c, "") for c in TOPIC_COLUMNS})
    tmp.replace(path)


# ---- Text helpers used by the checks ----

def norm(text: str) -> str:
    """Lower case, curly quotes made straight, markdown marks and extra spaces removed."""
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"[*_`]", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def plain_text(body: str) -> str:
    """The body as a reader sees it: link text kept, urls and heading marks dropped."""
    text = IMAGE_RE.sub(" ", body)
    text = LINK_RE.sub(lambda m: m.group(1), text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    return text


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z]+)?", text)


def first_paragraph(body: str) -> str:
    """The first block of text that is not a heading."""
    for block in re.split(r"\n\s*\n", body.strip()):
        block = block.strip()
        if block and not block.startswith("#"):
            return block
    return ""


def headings(body: str, level: int = 2) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(rf"^{'#' * level}(?!#)\s+(.+)$", body, re.M)]


def links(text: str) -> list[tuple[str, str]]:
    return [(m.group(1), m.group(2)) for m in LINK_RE.finditer(text)]


def all_text(post: Post) -> str:
    """Everything a reader can see: title, meta description, body and FAQ."""
    parts = [str(post.meta.get("title", "")), str(post.meta.get("meta_description", "")), post.body]
    for item in post.faq:
        if isinstance(item, dict):
            parts += [str(item.get("q", "")), str(item.get("a", ""))]
    return "\n".join(parts)


# ---- Rendering ----

def resolve_links(text: str, brand: dict, topics: dict[str, dict], strict: bool = True) -> str:
    """Swap product: and post: links for real urls. With strict=False a missing url
    becomes a #placeholder, for the local preview only."""
    def swap(m: re.Match) -> str:
        label, target = m.group(1), m.group(2)
        if target.startswith("product:"):
            key = target.split(":", 1)[1]
            url = ((brand.get("products") or {}).get(key) or {}).get("url") or ""
            if not url:
                if not strict:
                    return f"[{label}](#product-url-missing-{key})"
                raise RenderError(f"product '{key}' has no url in brand.md")
            return f"[{label}]({url})"
        if target.startswith("post:"):
            slug = target.split(":", 1)[1]
            url = (topics.get(slug) or {}).get("url", "")
            if not url:
                if not strict:
                    return f"[{label}](#not-live-yet-{slug})"
                raise RenderError(f"links to '{slug}', which is not live yet; publish it first or drop the link")
            return f"[{label}]({url})"
        return m.group(0)
    return LINK_RE.sub(swap, text)


def md_to_html(text: str) -> str:
    return markdown.markdown(text, extensions=["extra", "sane_lists"], output_format="html")


def faq_jsonld(post: Post) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": str(item["q"]).strip(),
             "acceptedAnswer": {"@type": "Answer", "text": plain_text(str(item["a"])).strip()}}
            for item in post.faq
        ],
    }
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def render_html(post: Post, brand: dict, topics: dict[str, dict], jsonld: bool = True,
                strict: bool = True) -> str:
    """The post content as Blogger stores it. The title is sent separately."""
    out = [md_to_html(resolve_links(post.body, brand, topics, strict))]
    if post.faq:
        out.append(f"<h2>{html.escape(FAQ_HEADING)}</h2>")
        for item in post.faq:
            out.append(f"<h3>{html.escape(str(item['q']).strip())}</h3>")
            out.append(md_to_html(resolve_links(str(item["a"]).strip(), brand, topics, strict)))
        if jsonld:
            out.append(faq_jsonld(post))
    return "\n".join(out)


def preview_page(post: Post, content: str) -> str:
    """A plain local page to read a post before it is pushed."""
    title = html.escape(str(post.meta.get("title", "")))
    meta = html.escape(str(post.meta.get("meta_description", "")))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{meta}">
<style>body{{font:17px/1.6 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem;color:#222}}
.meta{{background:#f4f1ea;padding:.75rem 1rem;border-radius:6px;font-size:14px}}</style>
</head><body>
<p class="meta"><b>Local preview, not live.</b> Search description to paste in Blogger: {meta}</p>
<h1>{title}</h1>
{content}
</body></html>
"""
