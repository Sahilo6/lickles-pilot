---
name: lickles-blog
description: Write the next Lickles blog posts for Blogspot from lickles-blog/topics.csv, check them with check.py, and push them to Blogger as drafts on the user's OK. Use for "/lickles-blog", "write the next blog posts", "Lickles blog", "SEO article for Lickles", or reading a Search Console export to plan new topics.
---

# Lickles blog routine

Everything lives in `lickles-blog/`. Read `lickles-blog/brand.md` in full before writing anything. Its rules are not optional.

## Arguments

- A number (`/lickles-blog 3`): write that many new posts. The default is 2. Never more than 3 in one batch.
- A slug: write or rewrite that post only.
- `queries <path to CSV>`: plan from a Search Console export (see the last section).

## Steps

1. **Pick topics.** From `lickles-blog/topics.csv`, take the next rows with status `idea`. Put seasonal rows first when their date is close (read the `season` and `notes` columns against today's date). Skip any row whose notes say it waits on Lickles, unless the user says it is cleared. In a batch of 2 or 3, take rows from different `pillar` values where the dates allow, so the blog grows across all pillars.
2. **Research each phrase on the open web.** Search the target phrase (generic words only, never client data). Note what the top pages cover, the "People also ask" questions and what is missing. Use that to plan a post that is more useful than what ranks today. Do not copy wording from any page.
3. **Write `lickles-blog/posts/<slug>.md`** to the format of `posts/office-snack-ideas.md`:
   - front matter: `title`, `meta_description`, `target_phrase`, `labels`, `products`, and `faq` with 3 to 5 real questions from step 2;
   - first paragraph: a 25 to 70 word direct answer that contains the target phrase;
   - `##` sections, with the target phrase in one of them; 800 words or more; practical steps and lists;
   - link Lickles products only as `[name](product:KEY)`, once or twice, where they fit naturally;
   - link one or two earlier live posts as `[text](post:SLUG)` when it helps the reader (only rows with status `live` in topics.csv).
4. **Hold the facts line.** No nutrition figures, no health claims, no claims about how Lickles makes its products, no prices, offers, ratings, customers, quotes or results. Never invent a number or a fact about Lickles. If a topic cannot be written without such a claim, stop and tell the user instead of writing around it.
5. **Check.** Run `cd lickles-blog && .venv/bin/python check.py <slug>` and fix every problem except "has no url in brand.md yet", which only Lickles can fix. Repeat until clean. Then set the row's status to `drafted` in topics.csv (a new row needs a `pillar` too) and run `.venv/bin/python track.py` so `TRACKER.md` shows the post.
6. **Show the user.** Run `.venv/bin/python blogger.py preview <slug>` for each post. Give them the preview paths, the titles and target phrases, and anything you were unsure of.
7. **Push only when the user says so:** `.venv/bin/python publish.py push <slug> ...` sends drafts to every platform that is set up (`publish.py targets` lists them; `--to blogger` or `--to wordpress` picks one). Relay what it prints: the search description and the permalink the approver must set in Blogger. Remind them that the drafts wait for Lickles to read and publish.
   - For Medium, LinkedIn or Substack, on request: `publish.py export <slug> --to medium,linkedin,substack`. Give the paths in `exports/`. Say that the Blogger post should be live first.
   - When the user says a post went live somewhere by hand, record it: `publish.py mark <slug> <platform> live <url>`.
   - For the demo blog copy, record pushes with `publish.py mark <slug> demo draft`.
8. Run `.venv/bin/python test_blog.py` if you changed any `.py` file.

## Planning from a Search Console export

When the user gives a Queries CSV: list the queries with impressions but few clicks. For each, say whether a post covers it already (and its position) or whether it should become a new `topics.csv` row. Suggest edits for posts in positions 8 to 20. Add new rows with status `idea` only after the user agrees.

## Never

- Publish, or ask any platform to publish. `blogger.py`, `platforms.py` and `publish.py` have no way to do it, and nothing should add one.
- Type a password, application password or token anywhere. The user puts them in `.secrets/` themselves.
- Raise the pace past 3 posts in a batch, or write near-copies of an existing post under a new phrase.
- Read `lickles-ops/data/`, the client's workbooks or any sales numbers for a post. This covers flavour names, recipes, ingredients and veg or non-veg status too: they come only from Lickles in writing or their public listings, never from the sheets or from notes about them.
- Put a real url into a post body. Product urls belong in `brand.md`, filled from Lickles' own listings.
