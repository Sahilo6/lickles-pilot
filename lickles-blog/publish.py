"""One command for every place a post goes. Drafts only, everywhere. Never publishes.

Run (from lickles-blog/):
  .venv/bin/python publish.py targets
        Which platforms are set up on this computer.
  .venv/bin/python publish.py push SLUG [SLUG ...] [--to blogger,wordpress]
        Check each post, then send it as a draft to every platform that is set up
        (or only the ones named). Updates the draft made before; never touches a live post.
  .venv/bin/python publish.py export SLUG [SLUG ...] --to medium,linkedin,substack
        Write a copy-ready page per platform in exports/PLATFORM/SLUG.html, with the
        steps to paste it in as a draft there.
  .venv/bin/python publish.py status
        Ask Blogger and WordPress which drafts went live, and record the links.
  .venv/bin/python publish.py mark SLUG PLATFORM STATE [URL]
        Record by hand what happened on a platform with no API, for example
        "mark office-snack-ideas medium live https://medium.com/...".
  .venv/bin/python publish.py track
        Rebuild TRACKER.md.

Every command ends by rebuilding TRACKER.md.
"""
from __future__ import annotations

import argparse
import sys
from types import SimpleNamespace

import blog
import blogger
import check
import platforms
import track

API_TARGETS = ("blogger", "wordpress")
EXPORT_TARGETS = tuple(platforms.EXPORTS)


def ready() -> dict[str, bool]:
    return {"blogger": blogger.BLOG_FILE.exists() and blogger.TOKEN_FILE.exists(),
            "wordpress": platforms.wordpress_ready()}


def _targets(raw: str | None, allowed: tuple[str, ...]) -> list[str]:
    names = [t.strip().lower() for t in (raw or "").split(",") if t.strip()]
    bad = [t for t in names if t not in allowed]
    if bad:
        raise SystemExit(f"Unknown platform: {', '.join(bad)}. Choose from {', '.join(allowed)}.")
    return names


def _checked(slugs: list[str]):
    """Load everything and run the checks. Returns (brand, posts, topics) or None if any post fails."""
    brand, posts, topics = blog.load_brand(), blog.load_posts(), blog.load_topics()
    failed = {s: p for s, p in check.check_all(brand, posts, topics, slugs).items() if p}
    if failed:
        for slug, problems in failed.items():
            print(f"FAIL {slug}")
            for line in problems:
                print(f"  - {line}")
        print("\nNothing was sent. Fix the problems above, then try again.")
        return None
    return brand, posts, topics


def _render(post, brand, topics) -> str:
    """HTML for platforms other than Blogger: no FAQ script (most strip it), plus a
    line pointing back to the Blogger post once it is live."""
    content = blog.render_html(post, brand, topics, jsonld=False)
    note = platforms.home_note(brand, topics.get(post.slug))
    return content + ("\n" + note if note else "")


def cmd_targets(args) -> int:
    r = ready()
    print(f"blogger     {'set up' if r['blogger'] else 'not set up'} (blogger.py auth)")
    print(f"wordpress   {'set up' if r['wordpress'] else 'not set up'} (.secrets/wordpress.json)")
    for name in EXPORT_TARGETS:
        print(f"{name:11} export only (publish.py export SLUG --to {name})")
    return 0


def push_wordpress(slugs, brand, posts, topics, wp: platforms.WordPress) -> int:
    rows = track.load_ledger()
    code = 0
    for slug in slugs:
        try:
            content = _render(posts[slug], brand, topics)
        except blog.RenderError as err:
            print(f"FAIL {slug} (WordPress): {err}")
            code = 1
            continue
        before = (track.find(rows, slug, "wordpress") or {}).get("remote_id", "")
        try:
            action, post_id, state, link = wp.push(posts[slug], content, before)
        except platforms.PushRefused as err:
            print(f"SKIP {slug} (WordPress): {err}")
            code = 1
            continue
        except platforms.PlatformError as err:
            print(f"FAIL {slug} (WordPress): {err}")
            code = 1
            continue
        if state != "draft":
            print(f"WARNING {slug}: WordPress reports status '{state}', not draft. Check it in WordPress now.")
            code = 1
        track.upsert(rows, slug, "wordpress", "live" if state == "publish" else "draft",
                     remote_id=post_id, url=link if state == "publish" else "")
        track.save_ledger(rows)
        print(f"{action.upper()} WordPress draft: {posts[slug].meta['title']}")
        print(f"  Slug and excerpt are set. If the site uses an SEO plugin, paste this as its meta description: "
              f"{posts[slug].meta['meta_description']}")
    if code == 0:
        print(f"\nWordPress drafts are in {wp.site}/wp-admin/edit.php?post_status=draft. Nothing was published.")
    return code


def cmd_push(args, blogger_service=None, wp_send=None) -> int:
    chosen = _targets(args.to, API_TARGETS)
    r = ready()
    if not chosen:
        chosen = [t for t in API_TARGETS if r[t]]
        if not chosen:
            print("No platform is set up yet. Run 'publish.py targets' to see what each needs.")
            return 1
    loaded = _checked(args.slugs)
    if loaded is None:
        return 1
    brand, posts, topics = loaded
    code = 0
    if "blogger" in chosen:
        print("== Blogger ==")
        code |= blogger.cmd_push(SimpleNamespace(slugs=args.slugs, no_jsonld=args.no_jsonld), service=blogger_service)
        topics = blog.load_topics()                     # Blogger ids and urls may have changed
    if "wordpress" in chosen:
        print("\n== WordPress ==")
        try:
            wp = platforms.WordPress(platforms.load_wordpress(), send=wp_send)
        except platforms.PlatformError as err:
            print(f"FAIL: {err}")
            code = 1
        else:
            code |= push_wordpress(args.slugs, brand, posts, topics, wp)
    track.write()
    print("\nTRACKER.md updated.")
    return code


def cmd_export(args) -> int:
    chosen = _targets(args.to, EXPORT_TARGETS)
    if not chosen:
        print(f"Say where to: --to {','.join(EXPORT_TARGETS)}")
        return 1
    loaded = _checked(args.slugs)
    if loaded is None:
        return 1
    brand, posts, topics = loaded
    rows = track.load_ledger()
    for slug in args.slugs:
        if not platforms.home_note(brand, topics.get(slug)):
            print(f"NOTE {slug}: the Blogger post is not live yet. Publish it there first, so search engines "
                  "see the blog as the original, then export again to get the 'first appeared on' line.")
        content = _render(posts[slug], brand, topics)
        for name in chosen:
            folder = platforms.EXPORTS_DIR / name
            folder.mkdir(parents=True, exist_ok=True)
            out = folder / f"{slug}.html"
            out.write_text(platforms.export_page(posts[slug], content, name), encoding="utf-8")
            row = track.find(rows, slug, name)
            if not row or row["state"] in ("", "exported", "removed"):
                track.upsert(rows, slug, name, "exported")
            print(f"Wrote {out}")
    track.save_ledger(rows)
    track.write()
    print("\nOnce pasted in and saved as a draft, record it: publish.py mark SLUG PLATFORM draft")
    return 0


def cmd_status(args, blogger_service=None, wp_send=None) -> int:
    r = ready()
    if r["blogger"] or blogger_service is not None:
        print("== Blogger ==")
        blogger.cmd_status(args, service=blogger_service)
    if r["wordpress"] or wp_send is not None:
        print("\n== WordPress ==")
        wp = platforms.WordPress(platforms.load_wordpress(), send=wp_send)
        rows = track.load_ledger()
        mine = [x for x in rows if x["platform"] == "wordpress" and x["remote_id"]]
        if not mine:
            print("Nothing has been pushed to WordPress yet.")
        for x in mine:
            state, link = wp.refresh(x["remote_id"])
            if state == "deleted":
                track.upsert(rows, x["slug"], "wordpress", "removed", note="deleted in WordPress; push again")
                x["remote_id"] = ""
            elif state == "publish":
                track.upsert(rows, x["slug"], "wordpress", "live", url=link)
            else:
                track.upsert(rows, x["slug"], "wordpress", "draft")
            print(f"{state:9} {x['slug']}{('  ' + link) if state == 'publish' else ''}")
        track.save_ledger(rows)
    if not (r["blogger"] or r["wordpress"] or blogger_service or wp_send):
        print("No platform with an API is set up yet.")
    track.write()
    return 0


def cmd_mark(args) -> int:
    if args.platform in ("written", "blogger"):
        print("Blogger is tracked from topics.csv; run 'publish.py status' instead.")
        return 1
    if args.slug not in blog.load_posts():
        print(f"No such post: {args.slug}")
        return 1
    if args.url and not args.url.startswith(("https://", "http://")):
        print("The link must start with https://")
        return 1
    try:
        track.record(args.slug, args.platform, args.state, url=args.url or None)
    except ValueError as err:
        print(err)
        return 1
    track.write()
    print(f"Recorded: {args.slug} is {args.state} on {args.platform}.")
    return 0


def cmd_track(args) -> int:
    return track.main([])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Send Lickles blog posts out as drafts. Never publishes.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("targets", help="which platforms are set up")
    p = sub.add_parser("push", help="check, then send drafts to Blogger and WordPress")
    p.add_argument("slugs", nargs="+")
    p.add_argument("--to", help="comma list: blogger,wordpress (default: every one that is set up)")
    p.add_argument("--no-jsonld", action="store_true", help="leave out Blogger's FAQ structured data")
    e = sub.add_parser("export", help="copy-ready pages for Medium, LinkedIn, Substack")
    e.add_argument("slugs", nargs="+")
    e.add_argument("--to", required=True, help="comma list: medium,linkedin,substack")
    sub.add_parser("status", help="which drafts went live")
    m = sub.add_parser("mark", help="record by hand what happened on a platform")
    m.add_argument("slug")
    m.add_argument("platform", choices=[p for p in track.PLATFORMS if p not in ("written",)])
    m.add_argument("state", choices=[s for s in track.STATES if s != "written"])
    m.add_argument("url", nargs="?")
    sub.add_parser("track", help="rebuild TRACKER.md")
    args = ap.parse_args(argv)
    return {"targets": cmd_targets, "push": cmd_push, "export": cmd_export, "status": cmd_status,
            "mark": cmd_mark, "track": cmd_track}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
