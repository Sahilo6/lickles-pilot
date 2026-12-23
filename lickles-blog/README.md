# Lickles blog: SEO articles on Blogspot

Articles that help Lickles show up when people search for a snack idea on Google, and when AI assistants (Google AI Overview, ChatGPT, Perplexity) answer those questions. Claude Code writes each post in a session. `check.py` holds it to the rules, and `blogger.py` puts it into Blogger **as a draft**. A person at Lickles reads every draft and presses Publish. Nothing here ever publishes.

Cost to run: ₹0. Blogger and its API are free, and there is no AI API bill because the writing happens in Claude Code. A custom domain is optional, about ₹800 to ₹1,200 a year.

**Status (22 Dec 2026):** built and tested (75 checks pass). One post is written (`posts/office-snack-ideas.md`). It is waiting on two things: Lickles agreeing to this as new scope, and their product links for `brand.md`. Nothing has been pushed to any blog.

## Files

| File | What it is |
|---|---|
| `HOW-TO.md` | Plain step-by-step for whoever runs the batches and publishes |
| `brand.md` | Front matter: product names and links, allowed outside links, banned words and claims, nutrition words. Below it: the writing guide |
| `topics.csv` | The keyword plan, one row per post: phrase, intent, product, season, status (`idea`, `drafted`, `pushed`, `live`), Blogger id and live url |
| `posts/<slug>.md` | One post each: front matter (title, meta description, target phrase, labels, products, FAQ) and a markdown body |
| `blog.py` | Loads the files and turns a post into Blogger HTML (product and post links, FAQ section, FAQ structured data) |
| `check.py` | The rules. `check.py` checks every post; `check.py SLUG` checks one |
| `blogger.py` | `auth`, `preview`, `push`, `status`. Drafts only |
| `test_blog.py` | 75 checks, with a fake Blogger that records every call |
| `../.claude/skills/lickles-blog/SKILL.md` | The routine `/lickles-blog` follows in Claude Code |

## Run

From `lickles-blog/` (Python 3.13, its own `.venv`):

```
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python test_blog.py                 # 75 checks
.venv/bin/python check.py                     # check every post
.venv/bin/python blogger.py preview SLUG      # writes preview/SLUG.html to read locally
.venv/bin/python blogger.py push SLUG         # checks, then creates or updates the draft
.venv/bin/python blogger.py status            # which drafts went live; records live urls
```

`check.py` fails `office-snack-ideas` today for one reason only: the product links in `brand.md` are empty. That is on purpose. No post can go out with a guessed link.

## What the checks enforce

- Title up to 60 characters. Meta description 120 to 155.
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

## Each batch (2 to 3 posts a week)

1. In Claude Code, run `/lickles-blog 3`. Claude picks the next `idea` rows from `topics.csv`, checks each phrase on the open web, writes the posts to `brand.md` and runs `check.py` until they pass.
2. Sahil reads each post (`blogger.py preview SLUG`) and asks for changes.
3. `blogger.py push SLUG ...` makes the drafts. It prints the search description and permalink to set.
4. **The approver at Lickles**, in Blogger, for each draft:
   - reads it in full and edits anything that is wrong;
   - in Post settings, pastes the **Search description** and sets the **Permalink** to Custom with the slug;
   - adds a real Lickles photo if wanted (never a stock photo that looks like a Lickles pack);
   - presses **Publish**.
5. Run `blogger.py status` so live urls land in `topics.csv`. Later posts can then link to them with `post:SLUG`.

Once a month, Sahil exports the **Queries** report from Search Console (Performance, Export, CSV). Claude reads it, adds new phrases to `topics.csv` and suggests updates to posts sitting in positions 8 to 20.

Two to three posts a week is the pace on purpose. Google demotes sites that publish large numbers of thin AI-written pages. Each post has to be useful on its own and read by a person before it goes live.

## Safety rules

- **Drafts only.** `push` inserts with `isDraft=True` and updates with `publish=False`. It refuses to touch a post that is already live or scheduled. The tests use a fake Blogger with no publish method at all.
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

No robot reads the apps' consumer search results: Blinkit's terms forbid robots and data gathering tools.
