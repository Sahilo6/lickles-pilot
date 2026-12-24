# Lickles blog: SEO articles on Blogspot

Articles that help Lickles show up when people search for a snack idea on Google, and when AI assistants (Google AI Overview, ChatGPT, Perplexity) answer those questions. Claude Code writes each post in a session. `check.py` holds it to the rules, and `blogger.py` puts it into Blogger **as a draft**. A person at Lickles reads every draft and presses Publish. Nothing here ever publishes.

Cost to run: ₹0. Blogger and its API are free, and there is no AI API bill because the writing happens in Claude Code. A custom domain is optional, about ₹800 to ₹1,200 a year.

**Status (24 Dec 2026):** built and tested (118 checks pass). Five posts are written. Three of them sit as drafts on a throwaway demo blog in Sahil's account. It waits on Lickles agreeing to this as new scope, their product links for `brand.md`, and their logins (Blogger author invite, and WordPress if they have a site). Nothing has gone to any Lickles blog. `TRACKER.md` shows every post and where it is.

Besides Blogger, posts can go as drafts to **WordPress** (real API) and as copy-ready pages for **Medium, LinkedIn and Substack** (no usable API, so a person pastes them in). See 'Other platforms' below.

## Files

| File | What it is |
|---|---|
| `HOW-TO.md` | Plain step-by-step for whoever runs the batches and publishes |
| `brand.md` | Front matter: product names and links, allowed outside links, banned words and claims, nutrition words. Below it: the writing guide |
| `topics.csv` | The keyword plan, one row per post: phrase, intent, product, season, status (`idea`, `drafted`, `pushed`, `live`), Blogger id, live url, notes and **pillar** (Everyday snacking, Recipes, Occasions, Makhana basics, New age, Global gourmet, Snack game of India, Non-veg flavours) |
| `TRACKER.md` | Every post: pillar, date written, check result, and its state on Blogger, WordPress, Medium, LinkedIn, Substack and the demo blog. Then the ideas still to write. Rebuilt by `track.py` and by every `publish.py` command; do not edit by hand |
| `tracker.csv` | The log behind `TRACKER.md`: one row per post per place, with state, id, link and dates. Blogger's state lives in `topics.csv` instead |
| `posts/<slug>.md` | One post each: front matter (title, meta description, target phrase, labels, products, FAQ) and a markdown body |
| `blog.py` | Loads the files and turns a post into Blogger HTML (product and post links, FAQ section, FAQ structured data) |
| `check.py` | The rules. `check.py` checks every post; `check.py SLUG` checks one |
| `blogger.py` | `auth`, `preview`, `push`, `status`. Drafts only |
| `publish.py` | One command for every platform: `targets`, `push` (Blogger and WordPress), `export` (Medium, LinkedIn, Substack), `status`, `mark`, `track`. Drafts only |
| `platforms.py` | The WordPress draft push and the export pages |
| `track.py` | Builds `TRACKER.md` from `tracker.csv`, `topics.csv` and `posts/` |
| `wordpress.example.json` | Template for `.secrets/wordpress.json` |
| `test_blog.py` | 118 checks, with a fake Blogger and a fake WordPress that record every call |
| `../.claude/skills/lickles-blog/SKILL.md` | The routine `/lickles-blog` follows in Claude Code |

## Run

From `lickles-blog/` (Python 3.13, its own `.venv`):

```
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python test_blog.py                 # 118 checks
.venv/bin/python check.py                     # check every post
.venv/bin/python blogger.py preview SLUG      # writes preview/SLUG.html to read locally
.venv/bin/python publish.py targets           # which platforms are set up here
.venv/bin/python publish.py push SLUG         # checks, then drafts on every platform set up
.venv/bin/python publish.py export SLUG --to medium,linkedin,substack
.venv/bin/python publish.py status            # which drafts went live; records live urls
.venv/bin/python publish.py mark SLUG medium live https://...   # record a hand-pasted post
.venv/bin/python track.py                     # rebuild TRACKER.md
```

`check.py` fails `office-snack-ideas` today for one reason only: the product links in `brand.md` are empty. That is on purpose. No post can go out with a guessed link.

## What the checks enforce

- Title up to 60 characters. Meta description 120 to 150 (Blogger's limit).
- The target phrase appears in the title, in the first paragraph and in one `##` heading.
- The first paragraph is a 25 to 70 word answer, the part AI answers quote. The body is at least 800 words. There is no H1 in the body.
- 3 to 5 FAQ items, each with a question and an answer. 1 to 5 labels.
- Links go only to `product:KEY` (url from `brand.md`), `post:SLUG` (an earlier post) or the short `allowed_links` list. No bare urls and no images.
- No banned word or claim (weight loss, diabetic, immunity, guilt-free, high protein, gluten-free and others, in any case).
- No nutrition figures: "12 g protein", "protein: 6 g", any kcal or calories number, any percent. Recipe amounts such as "2 tablespoons sugar" still pass.
- No em dashes.
- One target phrase per post, and the phrase matches its `topics.csv` row.

## One-time setup

1. **Lickles makes the blog** on their own Google account at blogger.com, for example `lickles.blogspot.com`. In Settings: HTTPS on, a blog description, and **Enable search description** on (so each post can carry its meta description). If Sahil is to push drafts, they invite him under Settings, Permissions, as an author.
2. **Google Cloud (Sahil, once):** at console.cloud.google.com make a project and enable the **Blogger API v3**. Set up the OAuth consent screen (External, add the signing-in account as a test user). Then make an OAuth client ID of type **Desktop app**, download the JSON and save it as `lickles-blog/.secrets/client_secret.json`.
3. **Sign in:** `.venv/bin/python blogger.py auth --blog-url https://NAME.blogspot.com`. A browser opens. Sign in with an account that can write to the blog. The token and blog id are saved in `.secrets/`, which git ignores.
4. **Search Console and Bing:** verify the blog in Google Search Console and in Bing Webmaster Tools, and submit `https://NAME.blogspot.com/sitemap.xml` to both. Bing matters because ChatGPT search draws on it.
5. **Links in:** link the blog from the Lickles website, Instagram bio and marketplace brand pages, so search engines find it and trust it sooner.
6. **Product links:** paste each product's public link (their site, Blinkit, Zepto or Amazon) into `brand.md`, and confirm the product names against the pack.
7. Optional: a custom domain such as `blog.<their site>` (Blogger Settings, Custom domain).

Test on a throwaway blog in Sahil's own account first: auth, push the sample post, confirm it shows under **Drafts**, push again and confirm it updated rather than duplicated. Then switch `auth` to the Lickles blog.

## Other platforms

Blogger stays the home of every post. The other platforms get a copy, and only after the Blogger post is live, so Google sees the blog as the original and ranks it rather than the copy.

| Platform | How | What Lickles gives | What the publisher does |
|---|---|---|---|
| WordPress (self-hosted, or a WordPress.com plan with plugins) | `publish.py push SLUG --to wordpress` sends a draft through the REST API, with the slug and excerpt set | The site address, and a user (Author or Editor) with an **application password** made under Users, Profile, Application Passwords | Reads the draft in wp-admin, pastes the meta description into the SEO plugin if there is one, presses Publish |
| Medium | `publish.py export SLUG --to medium` writes `exports/medium/SLUG.html`. Medium stopped issuing API tokens on 1 Jan 2025 | Nothing | Best: Import a story from the live Blogger link (Medium marks the blog as the original). Or paste the export and set the canonical link under Advanced settings. Saves as draft, then publishes |
| LinkedIn | `--to linkedin`. LinkedIn has no article API for this | Nothing | Write article on the company page, paste, leave in Drafts, publish |
| Substack | `--to substack`. Substack has no API | Nothing | New post, paste, Save draft, publish |

WordPress setup: copy `wordpress.example.json` to `.secrets/wordpress.json` and fill it in **yourself** (never paste the password into a chat). The site must use https. Then `publish.py targets` shows it as set up. An application password can be revoked in WordPress at any time without changing the login password.

On every platform the rule is the same: the tool makes drafts, a person publishes. WordPress pushes always send `status: draft` and leave alone any post that is published, scheduled, private or pending review. After a hand-pasted post goes live, record it with `publish.py mark SLUG PLATFORM live URL` so `TRACKER.md` stays true.

## Each batch (2 to 3 posts a week)

1. In Claude Code, run `/lickles-blog 3`. Claude picks the next `idea` rows from `topics.csv`, checks each phrase on the open web, writes the posts to `brand.md` and runs `check.py` until they pass.
2. Sahil reads each post (`blogger.py preview SLUG`) and asks for changes.
3. `publish.py push SLUG ...` makes the drafts on every platform set up. It prints the search description and permalink to set in Blogger.
4. **The approver at Lickles**, in Blogger, for each draft:
   - reads it in full and edits anything that is wrong;
   - in Post settings, pastes the **Search description** and sets the **Permalink** to Custom with the slug;
   - adds a real Lickles photo if wanted (never a stock photo that looks like a Lickles pack);
   - presses **Publish**.
5. Run `publish.py status` so live urls land in `topics.csv` and `TRACKER.md`. Later posts can then link to them with `post:SLUG`.
6. Once the Blogger post is live, copy it to the other platforms (see 'Other platforms') and record each with `publish.py mark`.

Once a month, Sahil exports the **Queries** report from Search Console (Performance, Export, CSV). Claude reads it, adds new phrases to `topics.csv` and suggests updates to posts sitting in positions 8 to 20.

Two to three posts a week is the pace on purpose. Google demotes sites that publish large numbers of thin AI-written pages. Each post has to be useful on its own and read by a person before it goes live.

## Safety rules

- **Drafts only.** `push` inserts with `isDraft=True` and updates with `publish=False`. It refuses to touch a post that is already live or scheduled. WordPress pushes always send `status: draft`. The tests use a fake Blogger and a fake WordPress with no way to publish.
- **No invented facts.** No nutrition figures, health claims, prices, offers, ratings, customer quotes or results. Nothing about how Lickles makes its products until Lickles confirms it in writing. Product links come only from `brand.md`.
- **No client data.** These tools never read `lickles-ops/data/`, sales numbers or the workbooks. A post is public text about snacks.
- **Secrets** stay in `.secrets/` (git ignores it). Never paste the client JSON or token into a chat.

## What to expect

- New blogspot posts usually take a few weeks to a few months to rank. Broad phrases like "makhana recipes" are crowded with bigger sites, so `topics.csv` leans on specific occasions and uses ("office snack ideas", "rice chips chaat", "lohri party snacks").
- The FAQ structured data is valid schema. Since 2023, though, Google shows FAQ rich results only for well-known government and health sites, so expect no FAQ box in Google. It still costs nothing and gives machines a clear question and answer structure. Push with `--no-jsonld` to leave it out.
- Blogger's API cannot set the search description or a custom permalink. That is why the approver sets them by hand.

## Search inside Blinkit, Zepto and Instamart (a note to pass on)

A blog does not change where Lickles appears when someone searches inside a quick-commerce app. That rank depends on:

- **Staying in stock** in each city and dark store. A stockout drops the product down the results, and it takes days to recover. The ops app's stock cover lines on the Today page help here.
- **Search words in the listing:** the product title and description should hold the words shoppers type (makhana, fox nut, phool makhana, rice chips, the flavour). Lickles edits these in its own seller portal. The wording is their call.
- **Ratings and reviews** on each app.
- **Ads**, which Lickles said are already handled.

The fuller plan for Blinkit search around the Shark Tank episode is in `for-client/Lickles_Shark_Tank_Plan.pdf` (section 6).

No robot reads the apps' consumer search results: Blinkit's terms forbid robots and data gathering tools.
