"""Checks for the Lickles press tools. Run:  .venv/bin/python test_press.py

No network. The facts below are SAMPLE values made up for the tests. They are
not Lickles facts and must never be copied into facts.md.
"""
from __future__ import annotations

import copy
import re
import tempfile
from pathlib import Path

import check
import press

PASSED = FAILED = 0


def ok(name: str, cond: bool, detail: object = ""):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  ok    {name}")
    else:
        FAILED += 1
        print(f"  FAIL  {name}  {detail}")


# ---- SAMPLE fixtures (made up, not Lickles facts) ----

SAMPLE = {
    "company": {"name": "Lickles", "founded_year": "2019", "city": "SampleCity",
                "website": "https://sample.example", "instagram": "https://sample.example/ig",
                "one_line": "SAMPLE one line about the brand.", "boilerplate": "SAMPLE boilerplate paragraph."},
    "founders": [{"name": "Sample Founder", "role": "Founder and CEO", "background": "SAMPLE background.",
                  "hometown": "SampleTown"}],
    "story": {"why_started": "SAMPLE why.", "milestone": "SAMPLE milestone.", "what_next": "SAMPLE next."},
    "quotes": {"founder_pre_air": "SAMPLE pre quote", "founder_post_air": "SAMPLE post quote",
               "founder_t30": "SAMPLE t30 quote", "founder_story": "SAMPLE story quote"},
    "products": [{"name": "Sample Makhana", "flavours": "Salted, Pepper"},
                 {"name": "Sample Rice Chips", "flavours": "Classic"}],
    "sold_on": "AppOne, AppTwo and AppThree",
    "shark_tank": {"season": "6", "air_date": "12 January 2027", "air_time": "8 pm",
                   "where_to_watch": "SampleTV", "can_announce_before_air": "yes",
                   "embargo_until": "8 pm IST, 12 January 2027", "outcome_public": True,
                   "outcome": "closes a deal with two Sharks", "sharks_in_deal": "Shark A and Shark B"},
    "numbers": {"cities_live": {"value": "14", "what": "cities", "stage": "any"},
                "after_air_figure": {"value": "3,500", "what": "orders in the first week", "stage": "post-air"}},
    "press_contact": {"name": "Sample Contact", "role": "Press", "email": "press@sample.example",
                      "phone": "+91 00000 00000"},
    "photos": "https://sample.example/photos",
}
BRAND = press.load_brand()        # the real banned list from lickles-blog/brand.md


def facts(**over) -> dict:
    f = copy.deepcopy(SAMPLE)
    for dotted, value in over.items():
        cur = f
        parts = dotted.split("__")
        for p in parts[:-1]:
            cur = cur[int(p)] if isinstance(cur, list) else cur[p]
        cur[parts[-1]] = value
    return f


def draft(body: str, kind="release", stage="post-air", subject="", name="t") -> press.Draft:
    meta = {"kind": kind, "stage": stage}
    if subject:
        meta["subject"] = subject
    return press.Draft(name=name, meta=meta, body=body, path=Path(f"{name}.md"))


def rules(d, f=None) -> list[str]:
    return [m for k, m in check.classify(d, f or SAMPLE, BRAND) if k == "rule"]


def waits(d, f=None) -> list[str]:
    return [m for k, m in check.classify(d, f or SAMPLE, BRAND) if k == "wait"]


def has(problems: list[str], needle: str) -> bool:
    return any(needle in p for p in problems)


CLEAN_POST = "Lickles {{shark_tank.outcome}} in {{company.city}}. It sells on {{sold_on}}."
PRE = "**EMBARGOED until {{shark_tank.embargo_until}}**\n\nLickles pitches on Shark Tank India on {{shark_tank.air_date}}."

print("\nFacts and filling")
ok("lookup walks lists", press.lookup(SAMPLE, "founders.0.name") == "Sample Founder")
ok("lookup reports a missing key", press.lookup(SAMPLE, "founders.3.name") is press.MISSING)
ok("a number entry reads as its value", press.as_text(SAMPLE["numbers"]["cities_live"]) == "14")
ok("a list reads 'A, B and C'", press.as_text(["A", "B", "C"]) == "A, B and C")
ok("fill puts in the facts", press.fill("{{founders.0.name}} in {{company.city}}", SAMPLE) == "Sample Founder in SampleCity")
try:
    press.fill("{{company.city}} {{founders.0.hometown}}", facts(founders__0__hometown=""))
    ok("fill refuses a blank fact", False)
except press.FillError as e:
    ok("fill refuses a blank fact", "founders.0.hometown" in str(e), e)
ok("preview marks a blank fact instead of failing",
   "fill: company.city" in press.fill("{{company.city}}", facts(company__city=""), mark_blanks=True))
blanks = press.blank_facts(facts(company__city="", numbers__after_air_figure__what=""))
ok("blank_facts lists blank fields", "company.city" in blanks and "numbers.after_air_figure.what" in blanks, blanks)
ok("blank_facts ignores the outcome_public flag", not any("outcome_public" in b for b in blanks), blanks)
ok("the real facts.md loads and has every group",
   all(k in press.load_facts() for k in ("company", "founders", "shark_tank", "numbers", "press_contact")))

print("\nClean drafts pass")
ok("a clean post-air release passes", rules(draft(CLEAN_POST)) == [] and waits(draft(CLEAN_POST)) == [],
   check.classify(draft(CLEAN_POST), SAMPLE, BRAND))
ok("a clean pre-air release passes", rules(draft(PRE, stage="pre-air")) == [], rules(draft(PRE, stage="pre-air")))
ok("a figure from facts.md passes", rules(draft("Lickles is in {{numbers.cities_live}} cities, 14 of them.", stage="any")) == [])
ok("Indian digit grouping matches facts", rules(draft("We saw 3500 orders.")) == [])
ok("numbered list markers are not figures", rules(draft("1. One\n2. Two\n3. Three", stage="any")) == [])

print("\nFigures only from facts.md")
r = rules(draft("Lickles grew 300 times in {{company.city}}.", stage="any"))
ok("a number not in facts.md fails", has(r, "the number 300 is not in facts.md"), r)
r = rules(draft("We are now in 2 crore homes.", stage="any"))
ok("a made-up crore figure fails", has(r, "the number 2 is not in facts.md"), r)
r = rules(draft("We saw 3,500 orders.", stage="pre-air", kind="social"))
ok("a post-air figure typed into a pre-air draft fails", has(r, "3500"), r)
r = rules(draft("We saw {{numbers.after_air_figure}} orders.", stage="pre-air", kind="social"))
ok("a post-air number fact in a pre-air draft fails", has(r, "only appear after the episode airs"), r)

print("\nFacts must exist and be filled")
r = rules(draft("Lickles was started by {{founders.0.nickname}}.", stage="any"))
ok("an unknown fact fails", has(r, "is not a fact in facts.md"), r)
r = rules(draft("About {{company}}.", stage="any"))
ok("a whole group is not a fact", has(r, "is a group"), r)
w = waits(draft(CLEAN_POST), facts(company__city=""))
ok("a blank fact makes the draft wait, not fail", has(w, "waits on company.city") and rules(draft(CLEAN_POST), facts(company__city="")) == [], w)

print("\nClaims and style")
r = rules(draft("Lickles makhana is guilt-free and great for weight loss.", stage="any"))
ok("banned claims from the blog list fail", has(r, "guilt-free") and has(r, "weight loss"), r)
r = rules(draft("A healthy snack that went viral.", stage="any"))
ok("press extra banned words fail", has(r, "'healthy'") and has(r, "'viral'"), r)
r = rules(draft("Each pack has 12 g protein.", stage="any"))
ok("a nutrition figure fails", has(r, "nutrition figure"), r)
r = rules(draft("Lickles \u2014 snacks.", stage="any"))
ok("an em dash fails", has(r, "em dash"), r)
r = rules(draft("Visit https://lickles.example now.", stage="any"))
ok("a typed link fails", has(r, "no typed links"), r)
r = rules(draft("Visit {{company.website}}.", stage="any"))
ok("a link from facts.md passes", r == [], r)

print("\nShark Tank stages")
r = rules(draft("Lickles got a deal with two Sharks.", stage="pre-air", kind="social"))
ok("a pre-air draft that tells the outcome fails", has(r, "outcome stays secret"), r)
r = rules(draft("Lickles {{shark_tank.outcome}}.", stage="pre-air", kind="social"))
ok("the outcome fact in a pre-air draft fails", has(r, "only appear after the episode airs"), r)
r = rules(draft("As seen on TV, Lickles.", stage="pre-air", kind="social"))
ok("'as seen on' before airing fails", has(r, "as seen on"), r)
r = rules(draft("As seen on Shark Tank India, Lickles {{shark_tank.outcome}}."))
ok("'as seen on' after airing passes", r == [], r)
r = rules(draft("Lickles pitches on Shark Tank India on {{shark_tank.air_date}}.", stage="pre-air"))
ok("a pre-air release without the embargo line fails", has(r, "EMBARGOED until"), r)
r = rules(draft("Lickles pitches on Shark Tank India.", stage="any"))
ok("a stage 'any' draft that mentions Shark Tank fails", has(r, "must not mention Shark Tank"), r)
r = rules(draft(PRE, stage="pre-air"), facts(shark_tank__can_announce_before_air="no"))
ok("a pre-air draft fails when the contract says no", has(r, "does not allow"), r)
w = waits(draft(PRE, stage="pre-air"), facts(shark_tank__can_announce_before_air=""))
ok("a pre-air draft waits while the contract answer is blank", has(w, "can_announce_before_air"), w)
w = waits(draft(CLEAN_POST), facts(shark_tank__outcome_public=False))
ok("a post-air draft waits until the episode has aired", has(w, "outcome_public"), w)
r = rules(draft("Here is a clip from the episode and the show logo.", stage="any"))
ok("offering show clips or logo fails", has(r, "show material"), r)

print("\nEmails")
r = rules(draft("Hi, a short note.", kind="pitch", stage="any"))
ok("a pitch without a subject fails", has(r, "needs a subject"), r)
long_body = " ".join(["word"] * 230)
r = rules(draft(long_body, kind="pitch", stage="any", subject="Hello"))
ok("a pitch over 200 words fails", has(r, "keep it to 200"), r)
r = rules(draft("Hi, a short note.", kind="pitch", stage="any", subject="x" * 120))
ok("a very long subject fails", has(r, "subject is too long"), r)

print("\nfacts.md rules")
p = check.check_facts(facts(company__one_line="A guilt-free snack \u2014 for all."), BRAND)
ok("a banned claim in facts.md fails", has(p, "guilt-free"), p)
ok("an em dash in facts.md fails", has(p, "em dash"), p)
p = check.check_facts(facts(numbers__cities_live={"value": "14", "what": "x", "stage": "soon"}), BRAND)
ok("a bad number stage fails", has(p, "stage must be"), p)
p = check.check_facts(facts(shark_tank__can_announce_before_air="maybe"), BRAND)
ok("a contract answer other than yes or no fails", has(p, "yes, no or blank"), p)
ok("the SAMPLE facts pass the facts rules", check.check_facts(SAMPLE, BRAND) == [], check.check_facts(SAMPLE, BRAND))
ok("the real facts.md passes the facts rules", check.check_facts(press.load_facts(), BRAND) == [])

print("\nThe real drafts")
real = press.load_drafts()
ok("there are drafts of every kind", {d.kind for d in real.values()} == set(press.KINDS), {d.kind for d in real.values()})
for name, d in real.items():
    ok(f"{name}: no broken rules against the real facts.md", rules(d, press.load_facts()) == [],
       rules(d, press.load_facts()))
    ok(f"{name}: passes fully once the SAMPLE facts are in", check.check_draft(d, SAMPLE, BRAND) == [],
       check.check_draft(d, SAMPLE, BRAND))

print("\nOutput")
d = real["pitch-startup"]
with tempfile.TemporaryDirectory() as tmp:
    paths = press.write_outputs(d, SAMPLE, Path(tmp))
    txt = paths[0].read_text()
    page = paths[1].read_text()
    ok("the text output starts with the subject", txt.startswith("Subject: Lickles on Shark Tank India: Sample Founder"), txt[:80])
    ok("the text output has no markdown marks or placeholders", "**" not in txt and "{{" not in txt, txt)
    ok("the html output has the filled facts", "SampleCity" in page and "{{" not in page)
    prev = press.write_preview(real["press-kit"], facts(company__city=""), Path(tmp))
    ok("a preview marks blanks in yellow", "class='blank'>[company.city]" in prev.read_text())
ok("plain text keeps link targets", press.to_plain("[site](https://a.example)") == "site (https://a.example)\n")

print("\nSafety")
src = "".join(Path(f).read_text() for f in ("press.py", "check.py"))
ok("no code reads the client's ops data", "lickles-ops" not in src)
ok("no code can send email", not re.search(r"smtplib|sendmail|gmail|requests\.post|urllib\.request", src))
outlets = press.load_outlets()
ok("outlets.csv loads", len(outlets) > 0)
ok("every outlet has a known type", all(r["type"] in press.OUTLET_TYPES for r in outlets),
   [r["outlet"] for r in outlets if r["type"] not in press.OUTLET_TYPES])
ok("every outlet has a known status", all(r["status"] in press.OUTLET_STATUSES for r in outlets),
   [r["outlet"] for r in outlets if r["status"] not in press.OUTLET_STATUSES])
ok("outlets.csv holds no personal email addresses", not any("@" in r["route"] and not r["route"].split("@")[0] in
   ("editor", "editorial", "news", "press", "tips", "stories", "info", "contact") for r in outlets))

print(f"\n{PASSED} passed, {FAILED} failed")
raise SystemExit(1 if FAILED else 0)
