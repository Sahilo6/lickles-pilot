"""Checks blog posts against the rules in brand.md before anything goes to Blogger.

Run:
  .venv/bin/python check.py              every post in posts/
  .venv/bin/python check.py SLUG ...     only these posts

It prints OK or the list of problems for each post, and exits 1 if any post
has a problem. blogger.py runs the same checks and refuses to push a post
that fails.
"""
from __future__ import annotations

import re
import sys

import blog

TITLE_MAX = 60
META_MIN, META_MAX = 120, 150  # Blogger's Search description box takes at most 150
MIN_WORDS = 800
LEAD_MIN, LEAD_MAX = 25, 70
FAQ_MIN, FAQ_MAX = 3, 5
LABELS_MIN, LABELS_MAX = 1, 5
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
UNITS = r"(?:g|gm|gms|grams?|mg|milligrams?|kcal|cal|calories)"
DASHES = ("\u2014", " \u2013 ")          # em dash, and a spaced en dash used as one


def nutrition_patterns(brand: dict) -> list[re.Pattern]:
    names = sorted((re.escape(w.lower()) for w in brand.get("nutrition_words") or []), key=len, reverse=True)
    pats = [re.compile(r"\d+(?:\.\d+)?\s*(?:kcal|calories)\b", re.I),
            re.compile(r"%|\d\s*(?:percent|per cent)\b", re.I)]
    if names:
        nw = "|".join(names)
        pats += [re.compile(rf"\d+(?:\.\d+)?\s*{UNITS}\s+(?:of\s+)?(?:{nw})\b", re.I),
                 re.compile(rf"\b(?:{nw})\s*[:\-\u2013]?\s*\d+(?:\.\d+)?\s*{UNITS}\b", re.I)]
    return pats


def banned_hits(text: str, brand: dict) -> list[str]:
    t = blog.norm(text)
    hits = []
    for term in brand.get("banned") or []:
        term = str(term).lower()
        if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", t):
            hits.append(term)
    return hits


def check_post(post: blog.Post, brand: dict, posts: dict[str, blog.Post],
               topics: dict[str, dict]) -> list[str]:
    """Every problem with one post, in plain words. An empty list means it can go."""
    p: list[str] = []
    m = post.meta

    if not SLUG_RE.match(post.slug):
        p.append(f"file name '{post.slug}' must be lower case words joined by hyphens")
    if post.slug not in topics:
        p.append("add a row for this slug to topics.csv")

    for key in ("title", "meta_description", "target_phrase", "labels", "products", "faq"):
        if not m.get(key):
            p.append(f"front matter is missing '{key}'")

    title = str(m.get("title") or "").strip()
    meta = str(m.get("meta_description") or "").strip()
    phrase = str(m.get("target_phrase") or "").strip()

    if len(title) > TITLE_MAX:
        p.append(f"title is {len(title)} characters; keep it to {TITLE_MAX}")
    if meta and not META_MIN <= len(meta) <= META_MAX:
        p.append(f"meta description is {len(meta)} characters; it must be {META_MIN} to {META_MAX}")

    row = topics.get(post.slug)
    if row and phrase and row["target_phrase"] and blog.norm(row["target_phrase"]) != blog.norm(phrase):
        p.append(f"target phrase '{phrase}' differs from topics.csv ('{row['target_phrase']}')")

    if re.search(r"^#(?!#)\s", post.body, re.M):
        p.append("the body has an H1 (# heading); Blogger's title is the H1, so start at ##")

    lead = blog.first_paragraph(post.body)
    lead_words = len(blog.words(blog.plain_text(lead)))
    if not LEAD_MIN <= lead_words <= LEAD_MAX:
        p.append(f"first paragraph is {lead_words} words; the short answer must be {LEAD_MIN} to {LEAD_MAX}")

    if phrase:
        n = blog.norm(phrase)
        if n not in blog.norm(title):
            p.append(f"target phrase '{phrase}' is not in the title")
        if n not in blog.norm(blog.plain_text(lead)):
            p.append(f"target phrase '{phrase}' is not in the first paragraph")
        if not any(n in blog.norm(h) for h in blog.headings(post.body, 2)):
            p.append(f"target phrase '{phrase}' is not in any ## heading")

    body_words = len(blog.words(blog.plain_text(post.body)))
    if body_words < MIN_WORDS:
        p.append(f"body is {body_words} words; it needs at least {MIN_WORDS}")

    labels = m.get("labels") or []
    if not isinstance(labels, list) or not LABELS_MIN <= len(labels) <= LABELS_MAX:
        p.append(f"labels must be a list of {LABELS_MIN} to {LABELS_MAX}")

    faq = m.get("faq") or []
    if not isinstance(faq, list) or not FAQ_MIN <= len(faq) <= FAQ_MAX:
        p.append(f"faq must have {FAQ_MIN} to {FAQ_MAX} questions")
    else:
        for i, item in enumerate(faq, 1):
            if not isinstance(item, dict) or not str(item.get("q") or "").strip() or not str(item.get("a") or "").strip():
                p.append(f"faq item {i} needs both q and a")

    # Links: products from brand.md, earlier posts, or the short allowlist. Nothing else.
    products = brand.get("products") or {}
    listed = m.get("products") or []
    if not isinstance(listed, list):
        listed = [listed]
    linked_products = set()
    allowed = {str(u).rstrip("/") for u in brand.get("allowed_links") or []}
    texts = [post.body] + [str(i.get("a", "")) for i in faq if isinstance(i, dict)]
    for text in texts:
        if blog.IMAGE_RE.search(text):
            p.append("no images in the markdown; add real Lickles photos in Blogger")
        for label, target in blog.links(text):
            if target.startswith("product:"):
                key = target.split(":", 1)[1]
                linked_products.add(key)
                if key not in products:
                    p.append(f"product link '{key}' is not in brand.md")
                elif not (products[key] or {}).get("url"):
                    p.append(f"product '{key}' has no url in brand.md yet (fill it from Lickles' own listing)")
            elif target.startswith("post:"):
                slug = target.split(":", 1)[1]
                if slug == post.slug:
                    p.append("a post must not link to itself")
                elif slug not in posts:
                    p.append(f"links to post '{slug}', which is not in posts/")
            elif target.rstrip("/") not in allowed:
                p.append(f"link '{target}' is not allowed; use product:KEY, post:SLUG or add it to allowed_links")
        stripped = blog.LINK_RE.sub("", text)
        for url in re.findall(r"https?://\S+", stripped):
            if url.rstrip("/.,)") not in allowed:
                p.append(f"bare link '{url}' is not allowed")
    for key in listed:
        if key not in products:
            p.append(f"front matter product '{key}' is not in brand.md")
        elif key not in linked_products:
            p.append(f"front matter lists product '{key}' but the post never links to it")
    for key in linked_products - set(listed):
        if key in products:
            p.append(f"the post links to product '{key}'; add it to the front matter products")

    # Claims, nutrition figures and style.
    text = blog.all_text(post)
    for term in banned_hits(text, brand):
        p.append(f"banned word or claim: '{term}'")
    seen = set()
    for pat in nutrition_patterns(brand):
        for hit in pat.finditer(text):
            s = hit.group(0)
            if s not in seen:
                seen.add(s)
                p.append(f"looks like a nutrition figure: '{s}'")
    for dash in DASHES:
        if dash in text:
            p.append("uses an em dash; use a comma, colon or new sentence")
            break

    return p


def check_all(brand: dict, posts: dict[str, blog.Post], topics: dict[str, dict],
              slugs: list[str] | None = None) -> dict[str, list[str]]:
    """Problems per post, including target phrases used by more than one post."""
    chosen = slugs or list(posts)
    out = {s: (check_post(posts[s], brand, posts, topics) if s in posts else ["no such file in posts/"])
           for s in chosen}
    by_phrase: dict[str, list[str]] = {}
    for s, post in posts.items():
        phrase = blog.norm(str(post.meta.get("target_phrase") or ""))
        if phrase:
            by_phrase.setdefault(phrase, []).append(s)
    for s in chosen:
        if s not in posts:
            continue
        phrase = blog.norm(str(posts[s].meta.get("target_phrase") or ""))
        others = [o for o in by_phrase.get(phrase, []) if o != s]
        if others:
            out[s].append(f"target phrase is also used by {', '.join(others)}; one phrase per post")
    return out


def main(argv: list[str]) -> int:
    brand, posts, topics = blog.load_brand(), blog.load_posts(), blog.load_topics()
    if not posts and not argv:
        print("No posts in posts/ yet.")
        return 0
    results = check_all(brand, posts, topics, argv or None)
    bad = 0
    for slug, problems in results.items():
        if problems:
            bad += 1
            print(f"FAIL {slug}")
            for line in problems:
                print(f"  - {line}")
        else:
            n = len(blog.words(blog.plain_text(posts[slug].body)))
            print(f"OK   {slug} ({n} words)")
    print(f"\n{len(results) - bad} of {len(results)} posts pass.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
