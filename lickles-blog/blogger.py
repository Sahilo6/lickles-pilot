"""Pushes checked posts to Blogger as drafts. It never publishes.

A person at Lickles reads each draft in Blogger and presses Publish.

Run (from lickles-blog/):
  .venv/bin/python blogger.py auth --blog-url https://NAME.blogspot.com
        Sign in with Google once (opens a browser) and remember which blog to use.
  .venv/bin/python blogger.py preview SLUG
        Write preview/SLUG.html to read the post locally. No sign-in needed.
  .venv/bin/python blogger.py push SLUG [SLUG ...] [--no-jsonld]
        Check each post, then create it as a draft, or update the draft made before.
  .venv/bin/python blogger.py status
        Ask Blogger which pushed posts are still drafts and which are live,
        and write the live urls into topics.csv (post:SLUG links need them).

Secrets live in .secrets/ (ignored by git):
  client_secret.json   the Desktop OAuth client from Google Cloud (you put it there)
  token.json           written by auth
  blog.json            the blog id and url, written by auth
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import blog
import check

HERE = Path(__file__).resolve().parent
SECRETS = HERE / ".secrets"
CLIENT_FILE = SECRETS / "client_secret.json"
TOKEN_FILE = SECRETS / "token.json"
BLOG_FILE = SECRETS / "blog.json"
PREVIEW_DIR = HERE / "preview"
SCOPES = ["https://www.googleapis.com/auth/blogger"]


class PushRefused(Exception):
    """The post on Blogger is live or scheduled, so this tool will not touch it."""


# ---- Google sign-in (only these functions import the Google libraries) ----

def _save_token(creds) -> None:
    SECRETS.mkdir(mode=0o700, exist_ok=True)
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    TOKEN_FILE.chmod(0o600)


def credentials(interactive: bool = False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES) if TOKEN_FILE.exists() else None
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_token(creds)
        return creds
    if not interactive:
        raise SystemExit("Not signed in. Run: .venv/bin/python blogger.py auth --blog-url https://NAME.blogspot.com")
    if not CLIENT_FILE.exists():
        raise SystemExit(f"Put the Desktop OAuth client JSON at {CLIENT_FILE} first (README, step 2).")
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES).run_local_server(port=0)
    _save_token(creds)
    return creds


def build_service(creds):
    from googleapiclient.discovery import build
    return build("blogger", "v3", credentials=creds, cache_discovery=False)


def load_blog() -> dict:
    if not BLOG_FILE.exists():
        raise SystemExit("No blog chosen yet. Run: .venv/bin/python blogger.py auth --blog-url https://NAME.blogspot.com")
    return json.loads(BLOG_FILE.read_text(encoding="utf-8"))


def _status_code(err: Exception) -> int | None:
    return getattr(getattr(err, "resp", None), "status", None)


# ---- The Blogger calls. Each takes the service, so tests can pass a fake one. ----

def push_post(service, blog_id: str, post: blog.Post, content: str, row: dict) -> tuple[str, str, str]:
    """Create the post as a draft, or update the draft made before.

    Returns (action, post_id, status). Never publishes: inserts use isDraft=True,
    updates use publish=False, and a post that is already live is left alone.
    """
    body = {"kind": "blogger#post", "title": str(post.meta["title"]).strip(),
            "content": content, "labels": [str(x) for x in post.meta.get("labels") or []]}
    post_id = (row.get("blogger_id") or "").strip()
    if post_id:
        try:
            current = service.posts().get(blogId=blog_id, postId=post_id, view="AUTHOR",
                                          fetchBody=False).execute()
        except Exception as err:                       # noqa: BLE001 - only a 404 is expected
            if _status_code(err) != 404:
                raise
            current = None                             # deleted in Blogger: make a fresh draft
        if current is not None:
            state = str(current.get("status", "")).upper()
            if state in ("LIVE", "SCHEDULED"):
                raise PushRefused(f"'{post.slug}' is {state.lower()} on Blogger. Edit it there, or "
                                  "switch it back to draft in Blogger and push again.")
            resp = service.posts().update(blogId=blog_id, postId=post_id, body=dict(body, id=post_id),
                                          publish=False, fetchBody=False).execute()
            return "updated", post_id, str(resp.get("status", "DRAFT")).upper()
    resp = service.posts().insert(blogId=blog_id, body=body, isDraft=True, fetchBody=False).execute()
    return "created", str(resp["id"]), str(resp.get("status", "DRAFT")).upper()


def refresh_status(service, blog_id: str, topics: dict[str, dict]) -> list[tuple[str, str]]:
    """Ask Blogger about every pushed post and record live urls. Returns (slug, state) pairs."""
    out = []
    for slug, row in topics.items():
        post_id = row.get("blogger_id", "")
        if not post_id:
            continue
        try:
            resp = service.posts().get(blogId=blog_id, postId=post_id, view="AUTHOR",
                                       fetchBody=False).execute()
        except Exception as err:                       # noqa: BLE001
            if _status_code(err) != 404:
                raise
            row.update(status="drafted", blogger_id="", url="", notes="deleted in Blogger; push again")
            out.append((slug, "deleted"))
            continue
        state = str(resp.get("status", "")).upper()
        if state == "LIVE":
            row.update(status="live", url=resp.get("url", row.get("url", "")))
        else:
            row["status"] = "pushed"
        out.append((slug, state.lower() or "unknown"))
    return out


# ---- Commands ----

def cmd_auth(args) -> int:
    creds = credentials(interactive=True)
    service = build_service(creds)
    info = service.blogs().getByUrl(url=args.blog_url).execute()
    SECRETS.mkdir(mode=0o700, exist_ok=True)
    BLOG_FILE.write_text(json.dumps({"id": info["id"], "name": info.get("name", ""),
                                     "url": info.get("url", args.blog_url)}, indent=1), encoding="utf-8")
    print(f"Signed in. Drafts will go to: {info.get('name', '')} ({info.get('url', args.blog_url)})")
    return 0


def cmd_preview(args) -> int:
    brand, posts, topics = blog.load_brand(), blog.load_posts(), blog.load_topics()
    PREVIEW_DIR.mkdir(exist_ok=True)
    for slug in args.slugs:
        if slug not in posts:
            print(f"No such post: {slug}")
            return 1
        content = blog.render_html(posts[slug], brand, topics, jsonld=False, strict=False)
        out = PREVIEW_DIR / f"{slug}.html"
        out.write_text(blog.preview_page(posts[slug], content), encoding="utf-8")
        print(f"Wrote {out}")
    return 0


def cmd_push(args, service=None) -> int:
    brand, posts, topics = blog.load_brand(), blog.load_posts(), blog.load_topics()
    results = check.check_all(brand, posts, topics, args.slugs)
    failed = {s: p for s, p in results.items() if p}
    if failed:
        for slug, problems in failed.items():
            print(f"FAIL {slug}")
            for line in problems:
                print(f"  - {line}")
        print("\nNothing was pushed. Fix the problems above, then push again.")
        return 1
    contents = {}
    for slug in args.slugs:
        try:
            contents[slug] = blog.render_html(posts[slug], brand, topics, jsonld=not args.no_jsonld)
        except blog.RenderError as err:
            print(f"FAIL {slug}: {err}\n\nNothing was pushed.")
            return 1

    blog_info = load_blog()
    service = service or build_service(credentials())
    code = 0
    for slug in args.slugs:
        row = topics[slug]
        try:
            action, post_id, state = push_post(service, blog_info["id"], posts[slug], contents[slug], row)
        except PushRefused as err:
            print(f"SKIP {slug}: {err}")
            code = 1
            continue
        row.update(blogger_id=post_id, status="pushed" if state == "DRAFT" else row.get("status", ""))
        blog.save_topics(topics)
        if state != "DRAFT":
            print(f"WARNING {slug}: Blogger reports status {state}, not DRAFT. Check it in Blogger now.")
            code = 1
        print(f"{action.upper()} draft: {posts[slug].meta['title']}")
        print(f"  Search description to paste in Blogger: {posts[slug].meta['meta_description']}")
        print(f"  Permalink to set in Blogger (Custom): {slug}")
    print(f"\nDrafts are in {blog_info.get('url', 'the blog')} under Posts > Drafts. Nothing was published.")
    return code


def cmd_status(args, service=None) -> int:
    topics = blog.load_topics()
    blog_info = load_blog()
    service = service or build_service(credentials())
    pairs = refresh_status(service, blog_info["id"], topics)
    blog.save_topics(topics)
    if not pairs:
        print("Nothing has been pushed yet.")
    for slug, state in pairs:
        url = topics[slug].get("url", "")
        print(f"{state:9} {slug}{('  ' + url) if url else ''}")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Push Lickles blog posts to Blogger as drafts. Never publishes.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("auth", help="sign in with Google and choose the blog")
    a.add_argument("--blog-url", required=True)
    p = sub.add_parser("preview", help="write a local HTML preview")
    p.add_argument("slugs", nargs="+")
    u = sub.add_parser("push", help="check, then create or update drafts")
    u.add_argument("slugs", nargs="+")
    u.add_argument("--no-jsonld", action="store_true", help="leave out the FAQ structured data")
    sub.add_parser("status", help="see which pushed posts are drafts and which are live")
    args = ap.parse_args(argv)
    return {"auth": cmd_auth, "preview": cmd_preview, "push": cmd_push, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
