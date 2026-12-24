# Lickles blog: how to run it

This is the step-by-step for whoever writes and sends the Lickles blog posts. `README.md` has the technical detail; you should not need it day to day.

## What it does

Lickles makes roasted makhana and brown rice chips. This tool writes blog posts on a free Blogger (blogspot) blog, so that Lickles shows up when people search Google, or ask ChatGPT and similar tools, for things like "office snack ideas" or "rice chips chaat". Each post is a useful article on a snack idea, recipe or occasion, with a link or two to a Lickles product.

One batch, start to finish:

1. You ask Claude Code for 2 or 3 posts. Claude picks the topics from a list, checks what already ranks on Google, and writes the posts.
2. A checker (`check.py`) tests each post against the rules below. Claude fixes anything it flags.
3. You read each post in your browser and ask Claude for changes.
4. One command sends the posts to Blogger **as drafts**.
5. Someone at Lickles reads each draft in Blogger and presses Publish.

It costs nothing to run. There is no AI bill, because the writing happens inside Claude Code.

## What it will never do

- **Publish.** The tool can only make drafts. A person at Lickles always presses Publish.
- **Make claims.** It never writes nutrition figures ("12 g protein", calories, any %), health claims ("weight loss", "gluten-free", "guilt-free" and others), prices, offers, ratings, reviews or invented facts about Lickles. The checker blocks them.
- **Link anywhere else.** Product links come only from `brand.md`, which Sahil fills from Lickles' own listings.

## Before the first real post

These have to be done first. Until then you can practise, but nothing goes to the real blog.

| What | Who | Status (23 Dec 2026) |
|---|---|---|
| Lickles agrees to the blog | Sahil | Not yet |
| Lickles creates the blog on their Google account and adds you as an author | Lickles | Not yet |
| Product links and exact product names in `brand.md` | Sahil, from Lickles | Not yet. `check.py` fails every post until this is done, on purpose |
| Google sign-in file (`client_secret.json`) | Sahil | Not yet |
| One test push to a throwaway blog | You or Sahil | Not yet |

## Set up on your computer (once)

1. **Unzip** the folder Sahil sent. Inside you will find `lickles-blog/` and a hidden `.claude/` folder. In Finder, press Cmd+Shift+. to see hidden folders. Keep the two folders side by side. Claude Code finds the routine in `.claude/`.
2. **Install** Python 3.13 (python.org) and Claude Code (claude.com/claude-code).
3. **In Terminal**, go into the folder and install what it needs:

   ```
   cd path/to/the/unzipped/folder/lickles-blog
   python3.13 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   .venv/bin/python test_blog.py
   ```

   The last line should end with `118 checks pass, 0 fail.` A few lines saying FAIL appear before that. They are expected, because some tests check that bad posts get blocked.
4. **Google sign-in.** Put the `client_secret.json` Sahil sends you (separately, never in a chat) into `lickles-blog/.secrets/`. Create the `.secrets` folder if it isn't there. Then run:

   ```
   .venv/bin/python blogger.py auth --blog-url https://NAME.blogspot.com
   ```

   A browser opens. Sign in with the Google account that is an author on the blog. It prints `Signed in. Drafts will go to: ...`.

**Practise on a blog of your own first.** Make a throwaway blog at blogger.com, sign in to that, push one post and check it appears under Posts, Drafts. Push it again and check it updated rather than making a second copy. Then run `auth` again with the real Lickles blog address.

## Each batch (2 to 3 posts a week)

1. **Open Claude Code** in the unzipped folder (the one that holds `lickles-blog/` and `.claude/`) and type:

   ```
   /lickles-blog 3
   ```

   Use 2 or 3. Never more than 3 at a time: Google pushes down sites that pour out lots of AI-written pages.
2. **Read every post.** Claude gives you a preview file for each, such as `lickles-blog/preview/kids-tiffin-snack-ideas.html`. Open it in a browser and read it in full, using the checklist below. Ask Claude for changes in plain words ("make the intro shorter", "drop tip 4, nobody does that").
3. **Send to Blogger.** When you are happy, tell Claude "push them". Claude runs the checker again and sends the posts as drafts to Blogger, and to WordPress if that is set up (`publish.py push`). If any post fails a check, nothing is sent. For each post it prints two things:

   ```
   Search description to paste in Blogger: ...
   Permalink to set in Blogger (Custom): ...
   ```

   Copy both. Blogger doesn't let the tool set them, so the publisher pastes them in by hand.
4. **Hand over to the publisher at Lickles** (or do this yourself if you are the publisher). In Blogger, for each draft:
   - read it and fix anything wrong;
   - open **Post settings**: paste the **Search description**, and under **Permalink** pick **Custom permalink** and type the slug;
   - add a real Lickles photo if you have one (never a stock photo made to look like a Lickles pack);
   - press **Publish**.
5. **After publishing,** run this so the tool records the live links (later posts can then link to earlier ones):

   ```
   cd lickles-blog && .venv/bin/python publish.py status
   ```
6. **Copy to other platforms** once the Blogger post is live (next section).

## Other platforms (after the Blogger post is live)

- **WordPress:** if Lickles has a WordPress site, the drafts go there too with the same push. Setup is in `README.md`, 'Other platforms'.
- **Medium, LinkedIn, Substack:** ask Claude to "export SLUG for medium" (or linkedin, substack). It writes a page in `lickles-blog/exports/` with steps at the top. Paste the article in, save it as a draft, and let the publisher press Publish. For Medium, the easiest way is Import a story with the live Blogger link.
- After a copy goes live, tell Claude the link, or run `publish.py mark SLUG medium live https://...`, so the tracker knows.

## The tracker

`lickles-blog/TRACKER.md` lists every post: its pillar, the day it was written, whether it passes the checks, and where it is (draft or live) on Blogger, WordPress, Medium, LinkedIn, Substack and the demo blog. Below that are the topics still to write, by pillar. It rebuilds itself after every push, export or status. Open it any time to see where things stand.

## Checklist before you push

- Is every fact true? If you are not sure, ask Claude where it came from, or cut it.
- Does it say anything about how Lickles makes its products, what is in them, or what they do for your body? That needs Lickles' written OK. Cut it.
- Any number other than a recipe amount ("2 tablespoons", "10 minutes")? Cut it.
- Would you find it useful if you had searched that phrase? If it is padding, ask Claude to shorten it.
- Does it read like a person wrote it?

## If something goes wrong

| You see | What to do |
|---|---|
| `product 'makhana' has no url in brand.md yet` | Product links aren't filled in yet. Ask Sahil. Don't type in a link yourself |
| `Not signed in` or `No blog chosen yet` | Run the `auth` command from setup step 4 |
| A sign-in error after weeks of working | Delete `lickles-blog/.secrets/token.json` and run `auth` again |
| `SKIP ... live` | That post is already published. The tool won't touch it. Edit it in Blogger directly |
| `WARNING ... not DRAFT` | Open Blogger now and check that post. Tell Sahil |
| A check you think is wrong | Ask Sahil. Don't edit `check.py` or `brand.md` to get a post through |

## Topics

The topic list is `lickles-blog/topics.csv`, with 25 topics in eight pillars: Everyday snacking, Recipes, Occasions, Makhana basics, New age, Global gourmet, Snack game of India and Non-veg flavours. The three non-veg topics wait on Lickles (the flavour's product name and link, and whether the pack is veg or non-veg). The `status` column moves from `idea` to `drafted` to `pushed` to `live`. Some topics have dates in the `notes` column (Lohri posts by 5 Jan, Holi by mid Feb). Claude puts those first when their date is close. To add a topic, ask Claude. Each topic needs its own search phrase that no other post uses.

## Rules

- Drafts only. 2 to 3 posts a week.
- No nutrition figures, health claims, prices, offers, ratings or made-up facts.
- Product links only from `brand.md`.
- Keep `.secrets/` private. Never paste its files into a chat or send them by email.
