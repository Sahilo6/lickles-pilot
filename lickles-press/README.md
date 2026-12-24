# Lickles press: articles around Shark Tank India

Press releases, journalist pitches, a press kit and founder posts for the weeks around Lickles' Shark Tank India episode. Claude Code writes the drafts in a session. `check.py` holds them to the rules. A person at Lickles sends every email and post themselves. **Nothing here sends anything.**

Cost to run: ₹0. No PR agency, no paid placements, no AI API bill.

**Status (24 Dec 2026):** built and tested (83 checks pass). Twelve drafts are written. Every one waits on facts that only Lickles can give: the air date, what her contract with the show allows before airing, her story, quotes and press contact. The plan behind it is `for-client/Lickles_Shark_Tank_Plan.pdf` (source `_source/shark-tank-plan.md`).

## How it works

- **`facts.md` is the only source of facts.** Its front matter holds every name, date, quote and number a draft may use, and starts blank. Below it is the questionnaire to send the CEO.
- **A draft never types a fact.** It writes `{{company.city}}` or `{{founders.0.name}}`, and the value comes from `facts.md` when the draft is rendered. A blank fact keeps the draft at WAIT.
- **Every number in a draft must also be in `facts.md`.** A made-up figure fails the check.
- **Stages keep the secret.** Each draft is `pre-air`, `post-air` or `any`:
  - `pre-air`: may say Lickles will appear, never the outcome. Releases and pitches carry the embargo line. All of it waits until `shark_tank.can_announce_before_air` is `yes`, and fails if it is `no`.
  - `post-air`: may tell the outcome and say "as seen on Shark Tank India". It waits until `shark_tank.outcome_public` is `true`.
  - `any`: safe to send today, so it must not mention the show at all.

## Files

| File | What it is |
|---|---|
| `facts.md` | Front matter: the facts. Below: the questions for the CEO |
| `drafts/*.md` | One draft each. Front matter: `kind` (kit, release, pitch, listicle, social), `stage`, `title`, and `subject` for emails |
| `outlets.csv` | Outlets by type, where each takes stories, the angle, when to send, and what happened |
| `press.py` | `facts`, `preview`, `render`, `outlets` |
| `check.py` | The rules. Prints OK, WAIT or FAIL for each draft |
| `test_press.py` | 83 checks, on made-up SAMPLE facts |
| `HOW-TO.md` | Step by step for whoever sends the drafts |
| `../.claude/skills/lickles-press/SKILL.md` | The routine `/lickles-press` follows in Claude Code |

## The drafts

| Draft | Stage | Send |
|---|---|---|
| `press-kit` | any | Link it from every pitch |
| `pitch-food`, `pitch-trade`, `listicle-pitch` | any | Now, before the episode |
| `release-pre-air`, `pitch-shark-tank` | pre-air | About 7 days before airing, embargoed, only if the contract allows |
| `linkedin-air-day` | pre-air | The day it airs, only if the contract allows |
| `release-post-air`, `pitch-startup`, `pitch-regional`, `linkedin-after-air` | post-air | The morning after |
| `release-t30` | post-air | About 30 days after, with one real figure |

## Run

From `lickles-press/` (Python 3.13, its own `.venv`; it reads the banned claims list from `../lickles-blog/`):

```
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python test_press.py              # 83 checks
.venv/bin/python check.py                   # facts.md and every draft
.venv/bin/python press.py facts             # what Lickles still has to confirm
.venv/bin/python press.py preview NAME      # out/NAME.preview.html, blanks in yellow
.venv/bin/python press.py render NAME       # out/NAME.txt and .html, only if check.py says OK
.venv/bin/python press.py outlets [TYPE]    # the outlet list
```

`out/` is ignored by git, since rendered drafts can hold facts under embargo.

## What the checks enforce

- Every `{{fact}}` exists in `facts.md`. A blank one makes the draft WAIT.
- No number that is not in `facts.md`. Post-air figures cannot appear in pre-air drafts.
- No typed links. Links come from `facts.md` (`{{company.website}}`, `{{photos}}`).
- The blog's banned claims and nutrition figure rules (from `lickles-blog/brand.md`), plus: healthy, healthier, nutritious, good for you. Drafts may not say viral, sold out, overnight success or record sales in their own words. If one is true, it comes from Lickles as a fact.
- No em dashes.
- The stage rules above. "As seen on" only after airing. No talk of a deal, equity or valuation before airing.
- No offering or describing the show's logo, clips, footage or trailer. Sony has reportedly sent legal notices over brands' use of episode clips. Using any of it needs written permission.
- Emails have a subject and stay under 200 words.

"Healthy" is banned because FSSAI limits health claims and Lickles has given us no label facts. If Lickles wants it, take it out of `EXTRA_BANNED_FACTS` in `check.py` and say so in `CLAUDE.md`.

## Safety rules

- **Nothing is sent from here.** No email library and no posting. A person at Lickles sends each one from their own account.
- **No invented facts.** Every fact and figure comes from Lickles in writing. Quotes are her words, approved by her.
- **No paid coverage made to look like news**, no fake reviews, no fake accounts.
- **Public routes only.** `outlets.csv` holds an outlet's own submission form or desk address, as shown on its site. No harvested personal email addresses.
- **No client data.** These tools never read `lickles-ops/data/` or the workbooks.
