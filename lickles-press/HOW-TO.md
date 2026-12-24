# How to send the Lickles press drafts

For whoever at Lickles (or Sahil) runs this. Nothing is sent automatically. You send every email and post yourself.

## Once: collect the facts

1. Send the CEO the questions at the bottom of `facts.md`. Ask the first three (the show) first.
2. Copy each answer into the front matter of `facts.md`, word for word for quotes. Keep the message the answer came in.
3. Run `.venv/bin/python press.py facts`. It lists what is still blank. A `*` means a draft needs it.
4. Run `.venv/bin/python check.py`. A draft at OK is ready.

## Before each send

1. `.venv/bin/python press.py render NAME` writes `out/NAME.txt` (for email) and `out/NAME.html` (to paste into Google Docs).
2. Read it in full. Fix anything wrong in `facts.md` or the draft, not in `out/`.
3. Replace `[first name]` and `[article title]` by hand for each person.
4. Send it from a Lickles email address, one person at a time. No mass mail and no BCC lists.
5. In `outlets.csv`, set `status` to `sent` and note the date. When an article appears, set `covered` and paste its link in `coverage_url`.

## The timeline (T = the day the episode airs)

| When | What |
|---|---|
| Now | `pitch-food` and `listicle-pitch` with samples. `pitch-trade`. Fill in `outlets.csv` routes |
| T-7 | Only if her contract allows: `release-pre-air` and `pitch-shark-tank` to the `shark-tank` outlets, embargoed |
| T-3 | Stock built up on every app (see the plan) |
| T-0 | `linkedin-air-day` if the contract allows. Watch stock on the ops app's Today page |
| T+0, after airing | Set `outcome_public: true` and fill `outcome` in `facts.md` |
| T+1 | `release-post-air` to everyone. `pitch-startup`, `pitch-regional`. `linkedin-after-air` |
| T+7 to T+30 | Follow up once with anyone who has not replied. `release-t30` with one real figure |

## Rules

- Before airing, never say what happened in the Tank, and never use the show's logo, clips or footage.
- Never pay for an article or offer payment. Samples are fine, with no conditions attached.
- Never post fake reviews or comments, or ask staff to post as customers.
- If a journalist asks for a figure that is not in `facts.md`, ask the CEO first.
