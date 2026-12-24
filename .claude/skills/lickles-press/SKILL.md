---
name: lickles-press
description: Write or update the Lickles press drafts for the Shark Tank India episode (press kit, releases, journalist pitches, founder LinkedIn posts), research outlets, and keep facts.md and outlets.csv current. Use for "/lickles-press", "press release for Lickles", "pitch journalists", "Shark Tank articles", "add outlets", or after the CEO sends answers to the facts questions.
---

# Lickles press routine

Everything lives in `lickles-press/`. Read `lickles-press/README.md` and `lickles-press/facts.md` before writing anything.

## Arguments

- none: run `check.py`, then report what is ready, what waits on which facts, and what to send next by the timeline in `HOW-TO.md`.
- `facts`: the user has the CEO's answers. Put them into `facts.md`.
- `draft NAME`: write or rewrite one draft.
- `outlets [TYPE]`: research outlets and fill `outlets.csv`.

## Steps

1. **Facts.** When the user gives answers, copy them into the front matter of `facts.md`. Quotes go in word for word. Never improve, round or guess a value. If an answer is unclear, ask. Set `shark_tank.outcome_public: true` only when the user says the episode has aired.
2. **Drafts.** Write `lickles-press/drafts/NAME.md` with front matter `kind`, `stage`, `title`, and `subject` for emails. Write every fact as `{{key}}` from `facts.md`, never typed. Need a new fact? Add a blank field to `facts.md` and a question below it. Do not fill it yourself.
   - `any` drafts must not mention Shark Tank.
   - `pre-air` releases and pitches start with `EMBARGOED until {{shark_tank.embargo_until}}` and never hint at the outcome.
   - Emails under 200 words: one reason this outlet would care, the facts, the press kit link, one ask.
3. **Outlets.** Search the open web for outlets that cover the angle, such as Shark Tank India episode coverage, quick commerce and D2C brands, snack round-ups, and best makhana lists. For each, find the submission route on the outlet's own site: a form, or a desk address it publishes for stories. Put the page in `route_source`. If you cannot find one, leave `route` blank with status `to-check`. Never collect personal email addresses from third-party sites. Search with generic words only, never client data.
4. **Check.** Run `cd lickles-press && .venv/bin/python check.py`. Fix every FAIL. WAIT is fine: it only waits on Lickles.
5. **Show the user.** `press.py preview NAME` for drafts at WAIT, `press.py render NAME` for drafts at OK. Give the paths and say what still waits.
6. Run `.venv/bin/python test_press.py` if you changed any `.py` file.

## Never

- Send an email, post or message, or add code that can. A person at Lickles sends everything.
- Invent a fact, number, quote, customer, result or "sold out" story. Figures come from `facts.md` only.
- Write that Lickles got a deal, or describe the episode, before `outcome_public` is true.
- Use or offer the show's logo, clips or footage, or write an ad that does.
- Suggest paid articles made to look like news, fake reviews, fake Reddit or social accounts, or Lickles writing its own Wikipedia page.
- Read `lickles-ops/data/`, the client's workbooks or any sales numbers.
