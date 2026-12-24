"""Checks for the Lickles blog tools. Run:  .venv/bin/python test_blog.py

No network: Blogger is replaced by a fake service that records every call,
so the tests can prove nothing is ever published.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import blog
import blogger
import check
import platforms
import publish
import track

PASSED = FAILED = 0


def ok(name: str, cond: bool, detail: object = ""):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  ok    {name}")
    else:
        FAILED += 1
        print(f"  FAIL  {name}  {detail}")


# ---- Fixtures ----

BRAND = {
    "products": {"makhana": {"name": "Test Makhana", "url": "https://shop.example/makhana"},
                 "rice-chips": {"name": "Test Rice Chips", "url": ""}},
    "allowed_links": ["https://lickles.example/about"],
    "banned": ["weight loss", "guilt-free", "cure", "immunity"],
    "nutrition_words": ["protein", "fibre", "fat", "sugar", "calories", "kcal"],
}
FILLER = ("Keep a small box in your bag and fill it each morning so the big pack stays closed. "
          "Toss the snack with chopped onion, tomato and coriander just before you eat it. ")
LEAD = ("Good desk snack ideas are dry, crunchy foods that keep in a drawer without a fridge "
        "and are easy to eat at a keyboard, such as roasted makhana, rice chips and fruit.")


def make_post(slug="desk-snack-ideas", **over) -> blog.Post:
    meta = {
        "title": "Desk snack ideas that stay crisp",
        "meta_description": "x" * 140,
        "target_phrase": "desk snack ideas",
        "labels": ["Snack ideas"],
        "products": ["makhana"],
        "faq": [{"q": f"Question {i}?", "a": "A plain answer in two sentences. It helps."} for i in range(3)],
    }
    body = over.pop("body", None)
    meta.update(over)
    if body is None:
        body = (f"{LEAD}\n\n## Why desk snack ideas matter\n\nTry [Test Makhana](product:makhana) at four.\n\n"
                + "## More tips\n\n" + FILLER * 25)
    return blog.Post(slug=slug, meta=meta, body=body, path=Path(f"{slug}.md"))


def topics_for(*slugs, phrase="desk snack ideas") -> dict:
    return {s: {c: "" for c in blog.TOPIC_COLUMNS} | {"slug": s, "target_phrase": phrase, "status": "drafted"}
            for s in slugs}


def problems(post, brand=BRAND, posts=None, topics=None):
    posts = posts if posts is not None else {post.slug: post}
    topics = topics if topics is not None else topics_for(post.slug)
    return check.check_post(post, brand, posts, topics)


def has(probs, text):
    return any(text in p for p in probs)


# ---- Fake Blogger ----

class HttpErr(Exception):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.resp = SimpleNamespace(status=status)


class Call:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error

    def execute(self):
        if self.error:
            raise self.error
        return self.result


class FakePosts:
    def __init__(self, svc):
        self.svc = svc

    def get(self, **kw):
        self.svc.calls.append(("get", kw))
        pid = kw["postId"]
        if pid not in self.svc.store:
            return Call(error=HttpErr(404))
        return Call(self.svc.store[pid])

    def insert(self, **kw):
        self.svc.calls.append(("insert", kw))
        pid = str(1000 + len(self.svc.store))
        status = "DRAFT" if kw.get("isDraft") else "LIVE"
        self.svc.store[pid] = {"id": pid, "status": status, "url": f"https://t.example/{pid}.html", **kw["body"]}
        return Call(self.svc.store[pid])

    def update(self, **kw):
        self.svc.calls.append(("update", kw))
        rec = self.svc.store[kw["postId"]]
        rec.update(kw["body"])
        if kw.get("publish"):
            rec["status"] = "LIVE"
        return Call(rec)


class FakeService:
    """Has no publish, revert or delete: a call to one would fail the test with AttributeError."""

    def __init__(self, store=None):
        self.store = store or {}
        self.calls: list[tuple[str, dict]] = []

    def posts(self):
        return FakePosts(self)


# ---- Tests ----

print("\n1. check.py: a good post passes")
good = make_post()
ok("good post has no problems", problems(good) == [], problems(good))

print("\n2. check.py: length and phrase rules")
ok("long title fails", has(problems(make_post(title="Desk snack ideas " + "y" * 60)), "title is"))
ok("short meta description fails", has(problems(make_post(meta_description="too short")), "meta description is"))
ok("long meta description fails", has(problems(make_post(meta_description="m" * 160)), "meta description is"))
p = problems(make_post(title="Snacks that stay crisp"))
ok("phrase missing from title fails", has(p, "not in the title"), p)
p = problems(make_post(body="## desk snack ideas\n\n" + "Short lead without it here at all, just words " * 2 + "\n\n" + FILLER * 25))
ok("phrase missing from first paragraph fails", has(p, "not in the first paragraph"), p)
p = problems(make_post(body=f"{LEAD}\n\n## Other\n\n[Test Makhana](product:makhana)\n\n" + FILLER * 25))
ok("phrase missing from every ## heading fails", has(p, "not in any ## heading"), p)
p = problems(make_post(body=f"{LEAD}\n\n## desk snack ideas\n\n[Test Makhana](product:makhana)\n\n" + FILLER * 3))
ok("body under 800 words fails", has(p, "it needs at least 800"), p)
p = problems(make_post(body=("word " * 90) + "desk snack ideas\n\n## desk snack ideas\n\n[M](product:makhana) " + FILLER * 25))
ok("a first paragraph over 70 words fails", has(p, "first paragraph is"), p)
ok("an H1 in the body fails", has(problems(make_post(body="# Big\n\n" + good.body)), "has an H1"))
ok("two FAQ items fail", has(problems(make_post(faq=good.meta["faq"][:2])), "faq must have"))
ok("an FAQ item without an answer fails", has(problems(make_post(faq=good.meta["faq"][:2] + [{"q": "Q?"}])), "needs both q and a"))
ok("missing labels fails", has(problems(make_post(labels=[])), "missing 'labels'"))
ok("a slug not in topics.csv fails", has(problems(good, topics={}), "add a row for this slug"))
ok("a bad file name fails", has(problems(make_post(slug="Desk_Snacks"), topics=topics_for("Desk_Snacks")), "lower case words"))
ok("phrase that differs from topics.csv fails",
   has(problems(good, topics=topics_for(good.slug, phrase="other phrase")), "differs from topics.csv"))

print("\n3. check.py: claims, nutrition figures and style")
ok("banned claim in body fails", has(problems(make_post(body=good.body + "\nGreat for weight loss.")), "'weight loss'"))
ok("banned claim matches any case", has(problems(make_post(title="Guilt-Free desk snack ideas")), "'guilt-free'"))
ok("banned word in an FAQ answer fails",
   has(problems(make_post(faq=good.meta["faq"][:2] + [{"q": "Q?", "a": "Builds immunity."}])), "'immunity'"))
ok("'cure' does not match inside 'secure'", problems(make_post(body=good.body + "\nKeep the lid secure.")) == [])
for bad in ["Each pack has 12 g protein.", "It gives 5 grams of fibre.", "Protein: 6 g a serving.",
            "Only 100 kcal.", "About 120 calories here.", "Twenty percent off is 20% off."]:
    ok(f"nutrition figure fails: {bad!r}", has(problems(make_post(body=good.body + "\n" + bad)), "nutrition figure"))
for fine in ["Add 2 tablespoons sugar and stir.", "Roast 100 g makhana for 8 minutes.", "Add 1 tsp salt."]:
    ok(f"recipe amount passes: {fine!r}", problems(make_post(body=good.body + "\n" + fine)) == [])
ok("an em dash fails", has(problems(make_post(body=good.body + "\nCrisp \u2014 and quick.")), "em dash"))

print("\n4. check.py: links")
ok("an outside link fails", has(problems(make_post(body=good.body + "\n[x](https://amazon.in/x)")), "is not allowed"))
ok("an allowlisted link passes", problems(make_post(body=good.body + "\n[About](https://lickles.example/about)")) == [])
ok("a bare url fails", has(problems(make_post(body=good.body + "\nSee https://foo.example/page")), "bare link"))
p = problems(make_post(products=["makhana", "rice-chips"], body=good.body + "\n[Chips](product:rice-chips)"))
ok("a product with no url fails", has(p, "has no url in brand.md yet"), p)
ok("an unknown product fails", has(problems(make_post(body=good.body + "\n[X](product:crackers)")), "not in brand.md"))
p = problems(make_post(body=good.body.replace("[Test Makhana](product:makhana)", "Test Makhana")))
ok("a listed product that is never linked fails", has(p, "never links to it"), p)
other = make_post(slug="tea-snacks", target_phrase="tea snacks")
posts = {good.slug: make_post(body=good.body + "\n[tea](post:tea-snacks)"), other.slug: other}
p = check.check_post(posts[good.slug], BRAND, posts, topics_for(good.slug))
ok("a link to an earlier post passes", p == [], p)
ok("a link to a missing post fails", has(problems(make_post(body=good.body + "\n[x](post:nope)")), "not in posts/"))
ok("a link to itself fails", has(problems(make_post(body=good.body + "\n[x](post:desk-snack-ideas)")), "link to itself"))
ok("an image fails", has(problems(make_post(body=good.body + "\n![pack](https://x.example/p.jpg)")), "no images"))

print("\n5. check.py: target phrases across posts")
twin = make_post(slug="desk-snacks-two")
res = check.check_all(BRAND, {good.slug: good, twin.slug: twin}, topics_for(good.slug, twin.slug))
ok("the same target phrase on two posts fails", has(res[good.slug], "also used by desk-snacks-two"), res)
ok("check_all reports an unknown slug", check.check_all(BRAND, {}, {}, ["ghost"])["ghost"] == ["no such file in posts/"])

print("\n6. blog.py: rendering")
html = blog.render_html(good, BRAND, {})
ok("product link becomes the brand.md url", 'href="https://shop.example/makhana"' in html)
ok("no product: or post: scheme left in the HTML", "product:" not in html and "post:" not in html)
ok("FAQ heading and questions are rendered", blog.FAQ_HEADING in html and "<h3>Question 0?</h3>" in html)
ld = html.split('<script type="application/ld+json">')[1].split("</script>")[0]
data = json.loads(ld.replace("<\\/", "</"))
ok("FAQ JSON-LD parses and lists every question", data["@type"] == "FAQPage" and len(data["mainEntity"]) == 3)
ok("jsonld=False leaves the script out", "ld+json" not in blog.render_html(good, BRAND, {}, jsonld=False))
ok("a table renders as <table>", "<table>" in blog.md_to_html("| a | b |\n|---|---|\n| 1 | 2 |"))
linked = make_post(body=good.body + "\n[tea](post:tea-snacks)")
try:
    blog.render_html(linked, BRAND, {})
    ok("a link to a post that is not live stops the render", False)
except blog.RenderError:
    ok("a link to a post that is not live stops the render", True)
live = {"tea-snacks": {"url": "https://t.example/tea.html"}}
ok("a link to a live post uses its url", 'href="https://t.example/tea.html"' in blog.render_html(linked, BRAND, live))
ok("strict=False gives a placeholder for the preview",
   "#not-live-yet-tea-snacks" in blog.render_html(linked, BRAND, {}, strict=False))
ok("front matter round trip", blog.split_front_matter("---\na: 1\n---\nbody\n") == ({"a": 1}, "body\n"))
try:
    blog.split_front_matter("no front matter")
    ok("a file without front matter is refused", False)
except ValueError:
    ok("a file without front matter is refused", True)

print("\n7. blogger.py: drafts only, never publish")
svc = FakeService()
row = {"blogger_id": ""}
action, pid, state = blogger.push_post(svc, "B1", good, "<p>x</p>", row)
ins = [kw for name, kw in svc.calls if name == "insert"]
ok("a new post is inserted", action == "created" and len(ins) == 1)
ok("insert asks for a draft", ins[0].get("isDraft") is True and state == "DRAFT")
ok("title and labels are sent", ins[0]["body"]["title"] == good.meta["title"] and ins[0]["body"]["labels"] == ["Snack ideas"])

svc.calls.clear()
action, pid2, state = blogger.push_post(svc, "B1", good, "<p>y</p>", {"blogger_id": pid})
upd = [kw for name, kw in svc.calls if name == "update"]
ok("a draft made before is updated, not duplicated", action == "updated" and pid2 == pid and len(svc.store) == 1)
ok("update says publish=False", upd and upd[0].get("publish") is False and state == "DRAFT")

svc.store[pid]["status"] = "LIVE"
svc.calls.clear()
try:
    blogger.push_post(svc, "B1", good, "<p>z</p>", {"blogger_id": pid})
    ok("a live post is refused", False)
except blogger.PushRefused:
    ok("a live post is refused", True)
ok("a refused push makes no update", not any(name == "update" for name, _ in svc.calls))

svc2 = FakeService()
action, _, _ = blogger.push_post(svc2, "B1", good, "<p>x</p>", {"blogger_id": "gone"})
ok("a draft deleted in Blogger is made again", action == "created" and len(svc2.store) == 1)
ok("no call anywhere used publish, revert or delete",
   all(name in ("get", "insert", "update") for name, _ in svc.calls + svc2.calls))

print("\n8. blogger.py: status")
store = {"1": {"id": "1", "status": "LIVE", "url": "https://t.example/live.html"},
         "2": {"id": "2", "status": "DRAFT"}}
tp = topics_for("a", "b", "c", "d")
tp["a"]["blogger_id"], tp["b"]["blogger_id"], tp["c"]["blogger_id"] = "1", "2", "9"
pairs = dict(blogger.refresh_status(FakeService(store), "B1", tp))
ok("a live post gets status live and its url", tp["a"]["status"] == "live" and tp["a"]["url"].endswith("live.html"))
ok("a draft stays pushed", tp["b"]["status"] == "pushed" and pairs["b"] == "draft")
ok("a post deleted in Blogger is cleared", pairs["c"] == "deleted" and tp["c"]["blogger_id"] == "")
ok("a row never pushed is skipped", "d" not in pairs)

print("\n9. blogger.py push command, end to end on temporary files")
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "posts").mkdir()
    brand = copy.deepcopy(BRAND)
    (tmp / "brand.md").write_text("---\n" + json.dumps(brand) + "\n---\nguide\n", encoding="utf-8")
    src = "---\n" + json.dumps(good.meta) + "\n---\n" + good.body
    (tmp / "posts" / f"{good.slug}.md").write_text(src, encoding="utf-8")
    blog.save_topics(topics_for(good.slug), tmp / "topics.csv")
    (tmp / "blog.json").write_text(json.dumps({"id": "B1", "url": "https://t.example"}), encoding="utf-8")
    saved = (blog.BRAND_FILE, blog.POSTS_DIR, blog.TOPICS_FILE, blogger.BLOG_FILE)
    blog.BRAND_FILE, blog.POSTS_DIR, blog.TOPICS_FILE = tmp / "brand.md", tmp / "posts", tmp / "topics.csv"
    blogger.BLOG_FILE = tmp / "blog.json"
    try:
        svc = FakeService()
        code = blogger.cmd_push(SimpleNamespace(slugs=[good.slug], no_jsonld=False), service=svc)
        row = blog.load_topics()[good.slug]
        ok("push returns 0 and records the draft id", code == 0 and row["blogger_id"] and row["status"] == "pushed", row)
        code = blogger.cmd_push(SimpleNamespace(slugs=[good.slug], no_jsonld=False), service=svc)
        ok("a second push updates the same draft", code == 0 and len(svc.store) == 1)

        bad = dict(good.meta, title="Weight loss desk snack ideas")
        (tmp / "posts" / f"{good.slug}.md").write_text("---\n" + json.dumps(bad) + "\n---\n" + good.body, encoding="utf-8")
        svc3 = FakeService()
        code = blogger.cmd_push(SimpleNamespace(slugs=[good.slug], no_jsonld=False), service=svc3)
        ok("a post that fails the checks is not pushed", code == 1 and svc3.calls == [])
    finally:
        blog.BRAND_FILE, blog.POSTS_DIR, blog.TOPICS_FILE, blogger.BLOG_FILE = saved

print("\n10. platforms.py: WordPress drafts only")


class FakeWP:
    """Stands in for a WordPress site. Records every call; has no way to publish."""

    def __init__(self):
        self.store, self.calls, self.next_id = {}, [], 100

    def __call__(self, method, url, body=None):
        self.calls.append((method, url, copy.deepcopy(body)))
        tail = url.split("/wp-json/wp/v2/posts", 1)[1]
        pid = tail.strip("/").split("?")[0]
        if method == "GET":
            return (200, dict(self.store[pid])) if pid in self.store else (404, {"code": "rest_post_invalid_id"})
        if method == "POST" and not pid:
            self.next_id += 1
            pid = str(self.next_id)
            self.store[pid] = dict(body, id=int(pid), link=f"https://wp.example/?p={pid}")
            return 201, dict(self.store[pid])
        if method == "POST" and pid in self.store:
            self.store[pid].update(body)
            return 200, dict(self.store[pid])
        return 404, {"code": "rest_post_invalid_id"}


wp_fake = FakeWP()
wp = platforms.WordPress({"site": "https://wp.example/", "user": "u", "app_password": "p"}, send=wp_fake)
action, pid, state, _ = wp.push(good, "<p>hi</p>")
ok("WordPress: first push creates a draft", action == "created" and state == "draft" and len(wp_fake.store) == 1)
sent = wp_fake.calls[-1][2]
ok("WordPress: sends slug, excerpt and status draft",
   sent["slug"] == good.slug and sent["excerpt"] == good.meta["meta_description"] and sent["status"] == "draft")
action, pid2, state, _ = wp.push(good, "<p>hi again</p>", pid)
ok("WordPress: second push updates the same draft", action == "updated" and pid2 == pid and len(wp_fake.store) == 1)
ok("WordPress: every write asks for draft, never publish",
   all(b.get("status") == "draft" for m, _, b in wp_fake.calls if m == "POST"))
wp_fake.store[pid]["status"] = "publish"
before = len(wp_fake.calls)
try:
    wp.push(good, "<p>x</p>", pid)
    refused = False
except platforms.PushRefused:
    refused = True
ok("WordPress: a published post is left alone", refused and all(m == "GET" for m, _, _ in wp_fake.calls[before:]))
for st in ("future", "private", "pending"):
    wp_fake.store[pid]["status"] = st
    try:
        wp.push(good, "<p>x</p>", pid)
        ok(f"WordPress: refuses a '{st}' post", False)
    except platforms.PushRefused:
        ok(f"WordPress: refuses a '{st}' post", True)
action, pid3, _, _ = wp.push(good, "<p>x</p>", "999")
ok("WordPress: a draft deleted there is made again", action == "created" and pid3 != "999")
try:
    platforms.WordPress({"site": "http://wp.example", "user": "u", "app_password": "p"}, send=wp_fake)
    ok("WordPress: refuses a site without https", False)
except platforms.PlatformError:
    ok("WordPress: refuses a site without https", True)
try:
    platforms.WordPress({"site": "https://wp.example", "user": "u", "app_password": "p"},
                        send=lambda *a, **k: (401, {"message": "Sorry, you are not allowed"})).push(good, "x")
    ok("WordPress: a refusal is reported, not hidden", False)
except platforms.PlatformError as err:
    ok("WordPress: a refusal is reported, not hidden", "401" in str(err))
ok("WordPress: refresh says deleted for a missing post", wp.refresh("12345") == ("deleted", ""))
ok("platforms.py has no publish function", not any("publish" in n.lower() for n in dir(platforms.WordPress)))

print("\n11. platforms.py: exports and the home link")
for name in platforms.EXPORTS:
    page = platforms.export_page(good, "<p>body</p>", name)
    ok(f"export for {name} says draft and holds the article",
       "draft" in page.lower() and "<p>body</p>" in page and "<script" not in page)
try:
    platforms.export_page(good, "x", "myspace")
    ok("export refuses an unknown platform", False)
except platforms.PlatformError:
    ok("export refuses an unknown platform", True)
ok("home note is empty until the Blogger post is live", platforms.home_note(BRAND, {"url": ""}) == "")
note = platforms.home_note(dict(BRAND, blog_name="Snack Notes"), {"url": "https://b.example/p.html"})
ok("home note links the live Blogger post", 'href="https://b.example/p.html"' in note and "Snack Notes" in note)

print("\n12. track.py: the ledger and TRACKER.md")
rows = []
track.upsert(rows, "a-post", "wordpress", "draft", remote_id="7", on="2026-12-24")
track.upsert(rows, "a-post", "wordpress", "live", url="https://wp.example/a", on="2026-12-30")
r = track.find(rows, "a-post", "wordpress")
ok("upsert keeps one row and the first date", len(rows) == 1 and r["first_date"] == "2026-12-24"
   and r["last_date"] == "2026-12-30" and r["remote_id"] == "7" and r["state"] == "live", r)
for bad_args in (("a-post", "myspace", "draft"), ("a-post", "medium", "published")):
    try:
        track.upsert(rows, *bad_args)
        ok(f"upsert refuses {bad_args[1:]}", False)
    except ValueError:
        ok(f"upsert refuses {bad_args[1:]}", True)
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "tracker.csv"
    track.save_ledger(rows, path)
    ok("ledger saves and loads", track.load_ledger(path) == rows)
ok("check_state: url-only problems mean ready",
   track.check_state(["product 'makhana' has no url in brand.md yet (fill it)"]) == "ready, needs product links")
ok("check_state: other problems mean fails", track.check_state(["x", "y"]) == "fails (2)")
tops = topics_for(good.slug)
tops[good.slug].update(pillar="Everyday", blogger_id="B9", status="live", url="https://b.example/g.html")
tops["idea-one"] = {c: "" for c in blog.TOPIC_COLUMNS} | {"slug": "idea-one", "target_phrase": "idea one",
                                                          "status": "idea", "pillar": "Non-veg flavours",
                                                          "notes": "Waits on Lickles: x"}
led = []
track.upsert(led, good.slug, "written", "written", on="2026-12-20")
track.upsert(led, good.slug, "medium", "exported", on="2026-12-21")
track.upsert(led, good.slug, "demo", "draft", on="2026-12-21")
md = track.build(BRAND, {good.slug: good}, tops, led, on="2026-12-24")
ok("tracker lists the post with its pillar and date", good.meta["title"] in md and "| Everyday | 2026-12-20 |" in md, md)
ok("tracker links a live Blogger post", "[live](https://b.example/g.html)" in md)
ok("tracker shows the Medium export and demo draft", "exported" in md and "Demo blog" in md)
ok("tracker counts live posts, not the demo blog", "**Live somewhere:** 1" in md)
ok("tracker lists ideas by pillar and flags waits", "**Non-veg flavours**" in md and "idea one (waits on Lickles)" in md)

print("\n13. publish.py: push, export and mark on temporary files")
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp / "posts").mkdir()
    (tmp / "brand.md").write_text("---\n" + json.dumps(BRAND) + "\n---\nguide\n", encoding="utf-8")
    (tmp / "posts" / f"{good.slug}.md").write_text("---\n" + json.dumps(good.meta) + "\n---\n" + good.body,
                                                   encoding="utf-8")
    blog.save_topics(topics_for(good.slug), tmp / "topics.csv")
    (tmp / "wordpress.json").write_text(json.dumps({"site": "https://wp.example", "user": "u",
                                                    "app_password": "p"}), encoding="utf-8")
    saved = (blog.BRAND_FILE, blog.POSTS_DIR, blog.TOPICS_FILE, platforms.WORDPRESS_FILE, platforms.EXPORTS_DIR,
             track.LEDGER_FILE, track.TRACKER_FILE)
    blog.BRAND_FILE, blog.POSTS_DIR, blog.TOPICS_FILE = tmp / "brand.md", tmp / "posts", tmp / "topics.csv"
    platforms.WORDPRESS_FILE, platforms.EXPORTS_DIR = tmp / "wordpress.json", tmp / "exports"
    track.LEDGER_FILE, track.TRACKER_FILE = tmp / "tracker.csv", tmp / "TRACKER.md"
    try:
        fake = FakeWP()
        code = publish.cmd_push(SimpleNamespace(slugs=[good.slug], to="wordpress", no_jsonld=False), wp_send=fake)
        row = track.find(track.load_ledger(), good.slug, "wordpress")
        ok("publish push: WordPress draft recorded in the ledger", code == 0 and row and row["state"] == "draft"
           and row["remote_id"], row)
        ok("publish push: no FAQ script sent to WordPress",
           "<script" not in next(b for m, _, b in fake.calls if m == "POST")["content"])
        code = publish.cmd_push(SimpleNamespace(slugs=[good.slug], to="wordpress", no_jsonld=False), wp_send=fake)
        ok("publish push: second push updates, no copy", code == 0 and len(fake.store) == 1)
        ok("publish push: TRACKER.md is rebuilt", (tmp / "TRACKER.md").exists()
           and good.meta["title"] in (tmp / "TRACKER.md").read_text(encoding="utf-8"))
        code = publish.cmd_export(SimpleNamespace(slugs=[good.slug], to="medium,substack"))
        ok("publish export: writes one page per platform", code == 0 and (tmp / "exports/medium" / f"{good.slug}.html").exists()
           and (tmp / "exports/substack" / f"{good.slug}.html").exists())
        ok("publish export: recorded as exported",
           track.find(track.load_ledger(), good.slug, "medium")["state"] == "exported")
        code = publish.cmd_mark(SimpleNamespace(slug=good.slug, platform="medium", state="live",
                                                url="https://medium.com/@x/p"))
        ok("publish mark: records a live link", code == 0
           and track.find(track.load_ledger(), good.slug, "medium")["url"] == "https://medium.com/@x/p")
        publish.cmd_export(SimpleNamespace(slugs=[good.slug], to="medium"))
        ok("publish export again does not undo 'live'",
           track.find(track.load_ledger(), good.slug, "medium")["state"] == "live")
        ok("publish mark: refuses a link that is not a url",
           publish.cmd_mark(SimpleNamespace(slug=good.slug, platform="medium", state="live", url="medium")) == 1)
        ok("publish mark: refuses Blogger (it is tracked from topics.csv)",
           publish.cmd_mark(SimpleNamespace(slug=good.slug, platform="blogger", state="live", url=None)) == 1)
        fake.store[row["remote_id"]]["status"] = "publish"
        publish.cmd_status(SimpleNamespace(), wp_send=fake)
        ok("publish status: a published WordPress post is recorded as live",
           track.find(track.load_ledger(), good.slug, "wordpress")["state"] == "live")
        bad = dict(good.meta, title="Weight loss desk snack ideas")
        (tmp / "posts" / f"{good.slug}.md").write_text("---\n" + json.dumps(bad) + "\n---\n" + good.body,
                                                       encoding="utf-8")
        fake2 = FakeWP()
        code = publish.cmd_push(SimpleNamespace(slugs=[good.slug], to="wordpress", no_jsonld=False), wp_send=fake2)
        ok("publish push: a post that fails the checks goes nowhere", code == 1 and fake2.calls == [])
    finally:
        (blog.BRAND_FILE, blog.POSTS_DIR, blog.TOPICS_FILE, platforms.WORDPRESS_FILE, platforms.EXPORTS_DIR,
         track.LEDGER_FILE, track.TRACKER_FILE) = saved

print("\n14. The real files in this folder")
real_brand = blog.load_brand()
real_topics = blog.load_topics()
real_posts = blog.load_posts()
ok("brand.md loads with products and banned words", real_brand["products"] and len(real_brand["banned"]) > 20)
ok("every topics.csv status is known", all(r["status"] in blog.STATUSES for r in real_topics.values()),
   [r["status"] for r in real_topics.values()])
ok("every topics.csv product is in brand.md (or empty while it waits on Lickles)",
   all(r["product_to_link"] in real_brand["products"]
       or (not r["product_to_link"] and "waits on lickles" in r["notes"].lower()) for r in real_topics.values()))
ok("every topics.csv row has a pillar", all(r["pillar"] for r in real_topics.values()))
ok("target phrases in topics.csv are unique",
   len({blog.norm(r["target_phrase"]) for r in real_topics.values()}) == len(real_topics))
ok("every post has a topics.csv row", all(s in real_topics for s in real_posts))
filled = copy.deepcopy(real_brand)
for item in filled["products"].values():
    item["url"] = item["url"] or "https://placeholder.example/"
res = check.check_all(filled, real_posts, real_topics)
ok("every real post passes once product urls are filled", all(not p for p in res.values()), res)

print(f"\n{PASSED} checks pass, {FAILED} fail.")
sys.exit(1 if FAILED else 0)
