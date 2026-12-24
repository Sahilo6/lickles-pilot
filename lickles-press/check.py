"""Checks the press drafts and facts.md before anything is rendered or sent.

Run:
  .venv/bin/python check.py              facts.md and every draft
  .venv/bin/python check.py NAME ...     only these drafts (facts.md is always checked)

Each draft gets one of:
  OK    ready to render and send
  WAIT  the writing passes; it only waits on facts Lickles has not confirmed
  FAIL  a rule is broken; fix the draft

It exits 1 if anything FAILs. press.py render refuses any draft that is not OK.
"""
from __future__ import annotations

import importlib.util
import re
import sys

import press

# The blog checker holds the claim and nutrition rules. Load it under its own
# name, since this file is also called check.py.
_spec = importlib.util.spec_from_file_location("blog_check", press.BLOG_DIR / "check.py")
blog_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(blog_check)

PITCH_MAX_WORDS = 200
SUBJECT_MAX = 90
NEEDS_SUBJECT = ("pitch", "listicle")
NEEDS_EMBARGO = ("release", "pitch")

# Words Lickles should not use about its own products in press, on top of the
# blog's banned list (FSSAI limits health claims; the facts come from Lickles).
EXTRA_BANNED_FACTS = ["healthy", "healthier", "nutritious", "good for you"]
# Claims a draft must never make in its own words. If true, they come from facts.md.
EXTRA_BANNED_DRAFTS = EXTRA_BANNED_FACTS + ["viral", "sold out", "overnight success", "record sales"]

# The deal outcome is secret until the episode airs.
OUTCOME_RE = re.compile(r"\b(deal with|got a deal|gets a deal|bagged|secured a deal|closed a deal|no deal|"
                        r"walked away|investment from|invested in|invests in|offer from|equity|valuation)\b", re.I)
SEEN_ON_RE = re.compile(r"\bas seen on\b", re.I)
SHARK_TANK_RE = re.compile(r"\bshark\s*tank\b", re.I)
# Using the show's material needs the producer's written permission.
SHOW_MATERIAL_RE = re.compile(r"\b(logo|logos|clip|clips|footage|screenshot|screen grab|trailer|"
                              r"promo video|still from)\b", re.I)
EMBARGO_PLACEHOLDER = "{{shark_tank.embargo_until}}"
URL_RE = re.compile(r"https?://|www\.", re.I)
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
LIST_MARK_RE = re.compile(r"^\s*\d+\.\s", re.M)
NUMBERS_ONLY_IN_FACTS = ("Every figure in a draft must come from facts.md. Write it as a fact such "
                         "as {{numbers.cities_live}}, or ask Lickles for it")


def norm_number(s: str) -> str:
    s = s.replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.lstrip("0") or "0"


def numbers_in(text: str) -> set[str]:
    return {norm_number(n) for n in NUMBER_RE.findall(text)}


def claim_hits(text: str, brand: dict, extra: list[str]) -> list[str]:
    hits = blog_check.banned_hits(text, brand)
    t = press.blogtools.norm(text)
    for term in extra:
        if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", t) and term not in hits:
            hits.append(term)
    return hits


def nutrition_hits(text: str, brand: dict) -> list[str]:
    """Nutrition figures, using the blog's patterns. A plain percent is left to the numbers
    rule, since a growth figure from facts.md may be a percent."""
    out: list[str] = []
    for pat in blog_check.nutrition_patterns(brand):
        if pat.pattern.startswith("%|"):
            continue
        for hit in pat.finditer(text):
            if hit.group(0) not in out:
                out.append(hit.group(0))
    names = [re.escape(w) for w in brand.get("nutrition_words") or []]
    if names:
        pct = re.compile(rf"\d+(?:\.\d+)?\s*(?:%|percent|per cent)\s+(?:less|more|lower|higher|of)?\s*"
                         rf"(?:{'|'.join(names)})\b", re.I)
        out += [h.group(0) for h in pct.finditer(text) if h.group(0) not in out]
    return out


def has_dash(text: str) -> bool:
    return any(d in text for d in blog_check.DASHES)


def check_facts(facts: dict, brand: dict) -> list[str]:
    """Rule problems inside facts.md itself. Blank facts are not problems here."""
    p: list[str] = []
    text = "\n".join(press.fact_strings(facts))
    for term in claim_hits(text, brand, EXTRA_BANNED_FACTS):
        p.append(f"facts.md has a banned word or claim: '{term}'. Ask Lickles to reword it")
    for s in nutrition_hits(text, brand):
        p.append(f"facts.md has what looks like a nutrition figure: '{s}'")
    if has_dash(text):
        p.append("facts.md uses an em dash; use a comma, colon or new sentence")
    if "{{" in text:
        p.append("facts.md must hold plain values, not {{...}} placeholders")
    if URL_RE.search(text):
        for s in press.fact_strings(facts):
            if URL_RE.search(s) and not s.strip().startswith("https://"):
                p.append(f"links in facts.md must be full https:// addresses: '{s.strip()}'")
    for key, entry in (facts.get("numbers") or {}).items():
        if not isinstance(entry, dict) or "value" not in entry:
            p.append(f"numbers.{key} must have value, what and stage")
        elif str(entry.get("stage") or "") not in ("any", "post-air"):
            p.append(f"numbers.{key} stage must be 'any' or 'post-air'")
    st = facts.get("shark_tank") or {}
    if str(st.get("can_announce_before_air") or "").strip().lower() not in ("", "yes", "no"):
        p.append("shark_tank.can_announce_before_air must be yes, no or blank")
    if not isinstance(st.get("outcome_public", False), bool):
        p.append("shark_tank.outcome_public must be true or false")
    return p


def check_draft(d: press.Draft, facts: dict, brand: dict) -> list[str]:
    """Every problem with one draft. Problems that start with 'waits on' are facts to collect."""
    return [m for _, m in classify(d, facts, brand)]


def classify(d: press.Draft, facts: dict, brand: dict) -> list[tuple[str, str]]:
    """(kind, message) pairs. kind is 'rule' for broken rules, 'wait' for facts still blank."""
    out: list[tuple[str, str]] = []

    def rule(msg: str):
        out.append(("rule", msg))

    if d.kind not in press.KINDS:
        rule(f"kind must be one of {', '.join(press.KINDS)}")
    if d.stage not in press.STAGES:
        rule(f"stage must be one of {', '.join(press.STAGES)}")
    raw = d.raw_text

    # Facts: every placeholder must be a known fact, and filled.
    for key in press.placeholders(raw):
        value = press.lookup(facts, key)
        if value is press.MISSING:
            rule(f"{{{{{key}}}}} is not a fact in facts.md; add it there or use an existing one")
        elif not press.is_leaf(value):
            rule(f"{{{{{key}}}}} is a group, not one fact; name the field inside it")
        elif not press.as_text(value):
            out.append(("wait", f"waits on {key} in facts.md"))
        if d.stage != "post-air" and press.number_stage(facts, key) == "post-air":
            rule(f"{{{{{key}}}}} may only appear after the episode airs; this draft is {d.stage}")

    # Figures: only from facts.md.
    bare = press.PLACEHOLDER_RE.sub(" ", raw)
    bare = LIST_MARK_RE.sub(" ", bare)
    allowed = set()
    for s in press.allowed_fact_strings(facts, d.stage):
        allowed |= numbers_in(s)
    for n in sorted(numbers_in(bare) - allowed):
        rule(f"the number {n} is not in facts.md. {NUMBERS_ONLY_IN_FACTS}")

    if URL_RE.search(bare):
        rule("no typed links; use a fact such as {{company.website}}")

    # Claims and style.
    for term in claim_hits(bare, brand, EXTRA_BANNED_DRAFTS):
        rule(f"banned word or claim: '{term}'")
    for s in nutrition_hits(bare, brand):
        rule(f"looks like a nutrition figure: '{s}'")
    if has_dash(raw):
        rule("uses an em dash; use a comma, colon or new sentence")
    if SHOW_MATERIAL_RE.search(bare):
        rule("mentions show material (logo, clips, footage, trailer). Using any of it needs the "
             "producer's written permission, so drafts do not offer or describe it")

    # Shark Tank stages.
    if d.stage == "any" and SHARK_TANK_RE.search(bare):
        rule("a stage 'any' draft can go out at any time, so it must not mention Shark Tank; "
             "make it pre-air or post-air")
    if d.stage != "post-air":
        if OUTCOME_RE.search(bare):
            rule(f"talks about a deal ('{OUTCOME_RE.search(bare).group(0)}'). The outcome stays secret "
                 "until the episode airs; only post-air drafts may say it")
        if SEEN_ON_RE.search(bare):
            rule("'as seen on' is only true after the episode airs; use it in post-air drafts only")
    st = facts.get("shark_tank") or {}
    if d.stage == "pre-air":
        if d.kind in NEEDS_EMBARGO and ("embargoed" not in bare.lower() or EMBARGO_PLACEHOLDER not in raw):
            rule(f"a pre-air {d.kind} must start with 'EMBARGOED until {EMBARGO_PLACEHOLDER}'")
        answer = str(st.get("can_announce_before_air") or "").strip().lower()
        if answer == "no":
            rule("Lickles' contract with the show does not allow talking about it before airing "
                 "(shark_tank.can_announce_before_air: no). This draft cannot go out until it airs")
        elif answer != "yes":
            out.append(("wait", "waits on shark_tank.can_announce_before_air: what Lickles' contract with "
                                "the show allows before airing"))
    if d.stage == "post-air" and st.get("outcome_public") is not True:
        out.append(("wait", "waits on the episode airing: set shark_tank.outcome_public to true in "
                            "facts.md once it has aired"))

    # Emails.
    if d.kind in NEEDS_SUBJECT:
        if not d.subject:
            rule("an email draft needs a subject in its front matter")
        elif len(press.PLACEHOLDER_RE.sub("x" * 12, d.subject)) > SUBJECT_MAX:
            rule(f"subject is too long; keep it near {SUBJECT_MAX} characters with facts filled in")
        n = len(blogtools_words(d.body))
        if n > PITCH_MAX_WORDS:
            rule(f"the email is {n} words; keep it to {PITCH_MAX_WORDS}")
    return out


def blogtools_words(md: str) -> list[str]:
    text = press.PLACEHOLDER_RE.sub("word", md)
    return press.blogtools.words(press.blogtools.plain_text(text))


def main(argv: list[str]) -> int:
    facts, brand, drafts = press.load_facts(), press.load_brand(), press.load_drafts()
    failed = 0
    fp = check_facts(facts, brand)
    if fp:
        failed += 1
        print("FAIL facts.md")
        for line in fp:
            print(f"  - {line}")
    else:
        print("OK   facts.md (rules only; run press.py facts for what is still blank)")
    names = argv or list(drafts)
    waiting = ready = 0
    for name in names:
        if name not in drafts:
            print(f"FAIL {name}: no such file in drafts/")
            failed += 1
            continue
        problems = classify(drafts[name], facts, brand)
        rules = [m for k, m in problems if k == "rule"]
        waits = [m for k, m in problems if k == "wait"]
        if rules:
            failed += 1
            print(f"FAIL {name}")
            for line in rules:
                print(f"  - {line}")
        elif waits:
            waiting += 1
            print(f"WAIT {name} ({len(waits)} facts to collect)")
        else:
            ready += 1
            print(f"OK   {name}")
        if rules and waits:
            print(f"  (and {len(waits)} facts to collect)")
    print(f"\nDrafts: {ready} ready, {waiting} waiting on facts, {failed - (1 if fp else 0)} failing.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
