"""Places a post can go besides Blogger. Drafts only, everywhere.

WordPress (self-hosted, or a WordPress.com plan that allows plugins) has a real
API: the post goes in as a draft through the REST API with an application
password. A person at Lickles publishes it in WordPress.

Medium, LinkedIn and Substack have no API this tool can use: Medium stopped
issuing API tokens on 1 Jan 2025, and LinkedIn and Substack offer none for
articles. For these, the tool writes a copy-ready page in exports/ with the
steps to paste it in and save it as a draft there.

No network in this file except WordPress's _http. Tests pass a fake send().
"""
from __future__ import annotations

import base64
import html
import json
import urllib.error
import urllib.request
from functools import partial
from pathlib import Path

import blog

HERE = Path(__file__).resolve().parent
SECRETS = HERE / ".secrets"
WORDPRESS_FILE = SECRETS / "wordpress.json"
EXPORTS_DIR = HERE / "exports"

# WordPress post states this tool will not touch: a person has published,
# scheduled, made private or sent it for review.
WP_HANDS_OFF = ("publish", "future", "private", "pending")


class PlatformError(Exception):
    """The platform said no, or the settings are wrong."""


class PushRefused(Exception):
    """The post is live or scheduled there, so this tool leaves it alone."""


# ---- Settings ----

def load_wordpress(path: Path | None = None) -> dict:
    path = path or WORDPRESS_FILE
    if not path.exists():
        raise PlatformError(f"WordPress is not set up. Copy wordpress.example.json to {path} "
                            "and fill it in yourself (README, 'Other platforms').")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    for key in ("site", "user", "app_password"):
        if not str(cfg.get(key) or "").strip():
            raise PlatformError(f"{path.name} is missing '{key}'")
    return cfg


def wordpress_ready(path: Path | None = None) -> bool:
    try:
        load_wordpress(path)
        return True
    except (PlatformError, ValueError):
        return False


# ---- WordPress ----

def _http(method: str, url: str, body: dict | None = None, *, auth: tuple[str, str],
          timeout: int = 30) -> tuple[int, object]:
    """One HTTPS call with Basic auth (user and application password)."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode("utf-8")).decode("ascii")
    req.add_header("Authorization", f"Basic {token}")
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:   # noqa: S310 - https only, checked below
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        try:
            payload = json.loads(err.read() or b"null")
        except ValueError:
            payload = None
        return err.code, payload


def _says(data: object) -> str:
    if isinstance(data, dict):
        return str(data.get("message") or data.get("code") or "")[:200]
    return ""


class WordPress:
    name = "wordpress"

    def __init__(self, cfg: dict, send=None):
        site = str(cfg["site"]).strip().rstrip("/")
        if not site.startswith("https://"):
            raise PlatformError("the WordPress site must start with https:// (the password is sent with every call)")
        self.site = site
        self.base = f"{site}/wp-json/wp/v2"
        self.send = send or partial(_http, auth=(str(cfg["user"]).strip(), str(cfg["app_password"]).strip()))

    def get(self, post_id: str) -> dict | None:
        status, data = self.send("GET", f"{self.base}/posts/{post_id}?context=edit")
        if status == 404:
            return None
        if status != 200 or not isinstance(data, dict):
            raise PlatformError(f"WordPress answered {status} for post {post_id}: {_says(data)}")
        return data

    def push(self, post: blog.Post, content: str, post_id: str = "") -> tuple[str, str, str, str]:
        """Create the post as a draft, or update the draft made before.

        Returns (action, post_id, state, link). Every call sends status=draft, and a
        post a person has published, scheduled or sent for review is left alone.
        """
        body = {"title": str(post.meta["title"]).strip(), "content": content,
                "excerpt": str(post.meta.get("meta_description") or "").strip(),
                "slug": post.slug, "status": "draft"}
        if post_id:
            current = self.get(post_id)
            if current is None:
                post_id = ""                             # deleted in WordPress: make a fresh draft
            elif str(current.get("status", "")).lower() in WP_HANDS_OFF:
                raise PushRefused(f"'{post.slug}' is '{current.get('status')}' on WordPress. Edit it there, "
                                  "or switch it back to draft in WordPress and push again.")
        if post_id:
            status, data = self.send("POST", f"{self.base}/posts/{post_id}", body)
            action = "updated"
        else:
            status, data = self.send("POST", f"{self.base}/posts", body)
            action = "created"
        if status not in (200, 201) or not isinstance(data, dict) or "id" not in data:
            raise PlatformError(f"WordPress answered {status}: {_says(data)}")
        return action, str(data["id"]), str(data.get("status", "")).lower(), str(data.get("link", ""))

    def refresh(self, post_id: str) -> tuple[str, str]:
        """(state, link) for a post pushed before. state is 'deleted' if it is gone."""
        data = self.get(post_id)
        if data is None:
            return "deleted", ""
        return str(data.get("status", "")).lower(), str(data.get("link", ""))


# ---- Copy-ready exports for platforms with no usable API ----

EXPORTS = {
    "medium": [
        "Best route, once the Blogger post is live: on Medium, open your profile menu, Stories, "
        "Import a story, and paste the live Blogger link. Medium copies the post and marks the "
        "Blogger page as the original, so Google keeps ranking the blog.",
        "Otherwise: New story, paste the title, then select and copy the article below and paste it in. "
        "Leave it as a draft. Under Story settings, Advanced, tick that it was first published "
        "elsewhere and paste the Blogger link.",
        "Add up to 5 topics (Medium's tags). Labels below are a start.",
    ],
    "linkedin": [
        "On LinkedIn (the Lickles company page if you post as the brand): Write article. Paste the "
        "title, then copy the article below and paste it in.",
        "Leave it unpublished: LinkedIn keeps it under Manage, Drafts until someone presses Publish.",
        "LinkedIn cannot mark another page as the original, so keep the 'first appeared on' line at the end.",
    ],
    "substack": [
        "On Substack: Dashboard, New post. Paste the title, then copy the article below and paste it in.",
        "Press Save draft, not Continue or Send. A person at Lickles publishes it.",
        "Substack cannot mark another page as the original, so keep the 'first appeared on' line at the end.",
    ],
}


def home_note(brand: dict, row: dict | None) -> str:
    """A closing line that points back to the live Blogger post, or '' if it is not live."""
    url = str((row or {}).get("url") or "").strip()
    if not url.startswith("https://") and not url.startswith("http://"):
        return ""
    name = html.escape(str(brand.get("blog_name") or "the Lickles blog"))
    return f'<p><em>This post first appeared on <a href="{html.escape(url)}">{name}</a>.</em></p>'


def export_page(post: blog.Post, content: str, platform: str) -> str:
    """A local page: steps at the top, then the article to copy."""
    if platform not in EXPORTS:
        raise PlatformError(f"no export for '{platform}'; choose from {', '.join(EXPORTS)}")
    title = html.escape(str(post.meta.get("title", "")))
    labels = html.escape(", ".join(str(x) for x in post.meta.get("labels") or []))
    steps = "\n".join(f"<li>{html.escape(s)}</li>" for s in EXPORTS[platform])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} ({platform} copy)</title>
<style>body{{font:17px/1.6 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem;color:#222}}
.steps{{background:#f4f1ea;padding:.75rem 1rem 0.5rem;border-radius:6px;font-size:14px}}
article{{border-top:2px dashed #ccc;margin-top:1.5rem;padding-top:1rem}}</style>
</head><body>
<div class="steps"><b>For {html.escape(platform.capitalize())}: save as a draft only. A person at Lickles publishes it.</b>
<ol>
{steps}
</ol>
<p>Labels: {labels}</p></div>
<article>
<h1>{title}</h1>
{content}
</article>
</body></html>
"""
