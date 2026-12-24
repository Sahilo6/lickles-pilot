# Lickles: quick-commerce ops pilot

Start here. This file tells Claude Code (or a person) what this project is, where things are, and the rules to follow.

## What this is

Lickles is an Indian healthy-snack brand (roasted makhana and brown rice chips) selling on Blinkit, Swiggy Instamart, Zepto, Flipkart Minutes and BB Now. Today someone downloads a CSV from each seller portal every day and pastes it into a master tracker.

Sahil is offering them a paid 2-week pilot (₹20,000): one combined daily view, three alerts (out of stock, near expiry, PO at risk) and a weekly production suggestion, running in an AWS account in the client's name: an upload page, one plain results page and a morning message.

This folder holds the sales-call material, a working demo on made-up data (`lickles-demo/`) and, since 21 Dec 2026, the app the client asked for on the call (`lickles-ops/`), which runs on their real workbooks.

## Status (19 Dec 2026)

- Done: demo web app, proposal deck (10 slides with the live demo last, plus a 7-slide appendix drawn from the ADRs), call prep, demo script, cost-optimisation research.
- Not started: the pilot build. It needs one real export from each portal and a copy of their tracker.
- Written 19 Dec 2026: Part B of `_source/PROMPT.md`, the follow-up build plan, in `_source/build-plan.md`. Decisions behind it in `docs/adr/`.
- Decided 19 Dec 2026: the pilot runs on AWS, not a Google Sheet. Deck, call prep, demo script and demo spec are updated. The build plan's pilot sections still say Google; the list is in `docs/adr/0004-builder-notes.html`.
- Ready for the call, 19 Dec 2026: page 1 of `call/Lickles_Call_Prep.pdf` is the whole call. The pilot starts Tue 22 Dec (day 10 is Wed 6 Jan). The ₹20,000 was priced on the Google Sheet effort (about 40 h); the AWS pilot is more work, so hold scope.
- Decided 21 Dec 2026: the call pitches the whole offer and the long game, not the 2-week pilot. Slide 8 is "What I can offer" (where we start, where it grows), slide 9 "How we'd work together". The pilot is called "the first step"; its price is said only when asked or with the close, and its length is not led with. The deck file is now `call/Lickles_Proposal_Deck.pptx`. The pilot note and BRD still say "pilot".
- After the call: fill in `_source/pilot-note.md` and rebuild; send it with the BRD (P1 questions only). Write the client's answers into the BRD and the open questions below.
- Call held 21 Dec 2026. The client liked the pitch and asked for something different from the pilot scope above: every formula in their three workbooks checked, the sheets updating on their own when portal data arrives, a production and raw material calculator, and one front end with only portal fetch, production plan, raw material calculator, daily sales tracker and a search bar. Red, yellow and green for falling quantities and production calls. No ads feature. It is built in Sahil's own AWS account for now.
- Built 21 Dec 2026 in `lickles-ops/`: the formula check (1,352 formula cells, 72 differ, all in the tracker's December block), the engine, the four tabs, the search bar (rules), three MOCK portals and the fetch robot with OTP by code box and saved login, and the AWS deploy scripts. 76 checks pass.
- Built 22 Dec 2026: Sheet check is now the first tab. Drop in any of the three workbooks, it is checked at once, and **Fix all** writes corrected copies, a change list and a fresh check to a folder on the Desktop (zip on the hosted app). It repairs any broken tracker month block, not just December, and the plan's typed copies. It leaves the client's questions alone. Needs LibreOffice; since 22 Dec the AWS image has it too, so Fix all works on the live link and gives a zip. Dropped workbooks also drive the tracker, plan and calculator tabs (a dropped tracker shows every day it holds); Back to the starting copies undoes it.
- Changed and redeployed 22 Dec 2026 (after a design review): the app opens on a **Today** page (what needs a look, red first, each line linking to its table). Tab order is Today, Sales, Plan, Materials, Fetch, Sheet check; phones get a bottom tab bar. Materials has one order table with editable stock. Portal fetch folds login settings, the AWS panel and a reset (which now asks first) into Setup. Sheet check adds **How your sheets are built**, a layout review counted from the files (`checks/structure.py`) with a suggested cleaner layout. 100 checks pass.
- Added 22 Dec 2026: **rolls from packets**, in their sheet only (Sahil's choice). Fix all writes a live rolls block into the corrected production plan's Production tab (columns H to N, settings in E3:H3): kg of printed roll per 2-design pair from the PI's 147 pouches a kg, a typed packet count per SKU if wanted, and a roll count once the kg in one roll is known. The app's pages are unchanged. 107 checks pass.
- Built 22 Dec 2026: the robot's steps for the **real** Blinkit portal (`lickles-ops/portals/blinkit.py`, on with `BLINKIT_MODE=real`). The client gave written OK. The robot logs in as its own portal user (she adds it under Settings, Users and Permissions), never with her login or inbox. It fetches sales, Stock on Hand and POs through Report Requests, opens only those pages, presses only named buttons and logs every non-GET request. Stock and PO readers (`engine/portal_files.py`) use the column names seen on screen; Portal fetch shows stock days of cover and open POs, and Today gets a line for each. 148 checks pass. Not yet run against the portal: it waits for the robot Gmail, the portal user, `.env`, and the terms question below.
- Terms, 22 Dec 2026: partnersbiz has no public terms. Blinkit's consumer terms (blinkit.com/terms) forbid robots and data gathering tools and getting around access limits. The supplier portal is covered by Lickles' own supplier agreement, which we have not seen. Ask the client to check it or ask their Blinkit account manager before the first real run. POs can come through Blinkit's own API (EDI Integration: PO and ASN only, API key), which is the sanctioned route.
- Built 22 Dec 2026 in `lickles-blog/` (new scope, not yet agreed with the client): SEO articles for a Blogspot blog. Claude Code writes each post in a session (`/lickles-blog`, no AI API bill), `check.py` holds it to the rules in `brand.md`, and `blogger.py` pushes it to Blogger **as a draft only**; someone at Lickles reads and publishes. Generic topics only (recipes, snack ideas, occasions) with product links and no nutrition figures or health claims. One post written (`office-snack-ideas`). It waits on the client's OK, their product links and their blog. 75 checks pass.
- Added 24 Dec 2026 in `lickles-blog/`: five posts written (three sit as drafts on Sahil's throwaway demo blog). `publish.py` sends drafts to Blogger and **WordPress** (REST API, application password), and writes copy-ready pages for **Medium, LinkedIn and Substack** (no usable API; a person pastes them in). Blogger stays the home; copies go out only after it is live. `TRACKER.md` lists every post, its pillar and its state on each platform, rebuilt after every push. `topics.csv` has a `pillar` column and 25 topics, including New age, Global gourmet, Snack game of India and Non-veg flavours (shrimp, tandoori). The non-veg topics wait on Lickles for the product name and link, and whether the pack is veg or non-veg. 118 checks pass. The full pipeline waits on Lickles' logins.
- Changed 23 Dec 2026: the hosted ops app has no password any more (Sahil's choice, to send the link to the client). Anyone with the link can see the real data and use every button.
- Call 24 Dec 2026: Lickles **will air on Shark Tank India soon** (date not yet given; Season 5 ran 5 Jan to 17 Mar 2026). Shark Tank is the CEO's top priority. She wants press articles around the episode like other show brands got, AI assistants recommending Lickles, and Lickles at the top of Blinkit search. Free route only (no PR agency, no paid placements). Built the same day: `for-client/Lickles_Shark_Tank_Plan.pdf` (source `_source/shark-tank-plan.md`) and `lickles-press/` (`/lickles-press`): a facts file with the questions for the CEO, a press kit, three releases, six pitches, two founder LinkedIn posts, an outlet list and a checker. 83 checks pass. Every draft waits on her facts.
- Built 24 Dec 2026: the **Shark Tank surge** panel at the foot of the ops app's Plan tab (`engine/surge.py`, `/api/surge`). Air date, a demand multiple (default 5) and surge days (default 3) in. Out: extra packets by SKU in whole cases, Blinkit stock left by the air date and packets to send (needs a Stock on Hand file), the extra materials and orders, and pouches against the PI. Blinkit only. The multiple, surge days and the 3 days before airing are assumptions for the client to confirm. 165 checks pass.
- Not done in `lickles-ops/`: the forwarded-mail OTP leg has not run on a real mailbox (needs the robot's Gmail and an app password). The Claude layer of the search bar is written but Bedrock refuses this AWS account until the Anthropic use case form is filled in. PO, invoice and assortment files need one real sample each. Nothing has touched a real portal.

## Folders

- `call/`: what is open on the call (call prep, deck, deck script, demo script).
- `for-client/`: what is sent after the call (pilot note draft, Business BRD).
- `reference/`: background reading, not for the call (cost research).
- `docs/`, `lickles-demo/`, `_source/`: decisions, the demo, and the sources behind every PDF and the deck. Edit the `_source/` file, then rebuild; never edit a PDF.
- `lickles-ops/`: the app on the client's real workbooks. `lickles-ops/data/` and `lickles-ops/runtime/` hold real client data and are ignored by git.
- `lickles-blog/`: the blog tool (brand rules, topic plan, posts, checker, Blogger draft push). `lickles-blog/.secrets/` holds the Google sign-in and is ignored by git.
- `lickles-press/`: the press tool for the Shark Tank episode (facts, drafts, outlet list, checker). Nothing in it sends anything. `lickles-press/out/` holds rendered drafts and is ignored by git.

## Which file to read

| File | What it covers |
|---|---|
| `_source/PROMPT.md` | The original brief: client, first-call notes, what was asked for |
| `_source/build-plan.md` | Part B: the build plan after the call. Phases, effort, prices, ingestion, data model, forecasting, LLM layer, operations, risks |
| `docs/adr/0000-index.html` | Architecture decisions as HTML pages with diagrams (start here; every page links from it): automating data ingestion on AWS (including the pilot), numbers never from an LLM, ₹ valued at MRP, and the UI/UX design spec (screens and features by stage). Client pages carry no code references or open fixes; those are in `docs/adr/0004-builder-notes.html` |
| `_source/call-prep.md` | Page 1: the call on one page. Then what to say, discovery questions (with BRD IDs), objections, the deck, after the call |
| `_source/pilot-note.md` | The one-page pilot note for the client, with blanks filled in after the call |
| `for-client/Lickles_Business_BRD.docx` | Requirements, assumptions (A01–A41) and design questions (Q01–Q59) for the client |
| `_source/demo-spec.md` | Build spec for the demo. Section 12 describes the current web app |
| `_source/deck-script.md` | What to say on each slide of the deck, with timings, appendix answers and a 15-minute version |
| `_source/demo-script.md` | The 4-minute click-by-click script |
| `_source/cost-optimisation.md` | Research on discounts, ad spend and batch sizing |
| `_source/README.md` | Which source makes which file, and how to rebuild the PDFs and the deck |
| `lickles-ops/README.md` | The ops app: how to run, test and deploy it, what each file does, the OTP routes, the search bar, known limits |
| `lickles-ops/DESIGN.md` | Where the ops app's look differs from the demo, and the traffic-light rules |
| `for-client/Lickles_Formula_Check.pdf` | The formula check report, printed from the ops app. Real numbers, so git ignores it |
| `for-client/corrected-sheets/` | Corrected copies of the three workbooks and a change list, from `lickles-ops/checks/correct.py`. Real numbers, so git ignores it |
| `for-client/rolls calculator- small pack.xlsx` | Standalone rolls calculator for the 22 small packs (20 g) in the client's Small Packs master sheet: packets and roll stock (22 Dec 2026) in, roll kg to order per 2-design pair out. Built by a script from the master sheet, the plan's packets and the stock Lickles reported. Real numbers, so git ignores it |
| `lickles-blog/README.md` | The blog tool: setup, the batch routine, other platforms (WordPress, Medium, LinkedIn, Substack), what the checks enforce, the safety rules, and a note on search inside Blinkit and Zepto |
| `lickles-blog/TRACKER.md` | Every blog post written, its pillar, check result and state on each platform, and the topics still to write. Rebuilt by `track.py` |
| `lickles-blog/brand.md` | Product links, banned words and claims, and the writing guide for every post |
| `lickles-press/README.md` | The press tool: how the facts, stages and checks work, the drafts and when each is sent |
| `lickles-press/facts.md` | Every fact a press draft may use, filled only from what Lickles confirms in writing, and the questions for the CEO |
| `for-client/Lickles_Shark_Tank_Plan.pdf` | The plan for the CEO: contract first, timeline, press, stock for the spike, AI recommendations, Blinkit search |
| `lickles-demo/README.md` | How to run the demo, reset it, and what each code file does |
| `lickles-demo/PRODUCT.md` | Who the app is for and its product principles |
| `lickles-demo/DESIGN.md` | Colours, type and motion |

## Run the demo

From `lickles-demo/` (Python 3.13):

```
pip install -r requirements.txt && python -m playwright install chromium
python test_logic.py     # 23 checks
python server.py         # http://localhost:8600
```

It should open at ₹3.62 lakh at risk in 18 alerts. After the fetch it drops to ₹2.33 lakh in 5 alerts. Reset with `curl -X POST localhost:8600/api/reset`.

## Run the ops app

From `lickles-ops/` (Python 3.13, its own `.venv`):

```
.venv/bin/python test_ops.py     # 165 checks
.venv/bin/python server.py       # http://localhost:8700
```

It opens with Blinkit sales to 14 Dec 2026 (907 sale lines, 2,633 units). "Fetch now" brings 15 to 18 Dec from the Blinkit MOCK portal (127 lines, 496 units). At 14 Dec the plan for 2,10,000 packets equals their sheet. Reset with `curl -X POST localhost:8700/api/reset`.

## How the demo fits together

1. `generate_data.py` writes the made-up data (fixed seed, same files every run).
2. `fetcher.py` is a Playwright robot that logs into the mock portals in `mock_portal.py` and downloads each report.
3. `normalize.py` reads five different file layouts into one clean table and rejects bad files.
4. `logic.py` (alerts, demand, production) and `drivers.py` (search rank, ads, discounts, profit per pack) do the maths.
5. `ask.py` answers six fixed questions by running the query shown under each (DuckDB, in memory, on the same tables). A test checks each query against a separate pandas calculation.
6. `server.py` (FastAPI) serves all of it to the plain HTML, CSS and JS page in `web/`. `app.py` is an older Streamlit fallback.

There is no database server, no LLM and no API key in the demo. DuckDB runs inside the Python process.

## Rules

- In `lickles-demo/` and the call material, all data is synthetic. Keep it labelled as sample data, and never invent Lickles numbers, customers or results.
- `lickles-ops/` runs on the client's real workbooks. They stay out of git, out of the container image and out of any chat or outside service. Only the app's own pages and `for-client/Lickles_Formula_Check.pdf` show them.
- Questions about the client's sheets (moisture loss, prawn cracker base, recipe notes, thresholds) are the client's call. Show both figures and ask through Sahil. Do not pick.
- Costs, margins, batch sizes and lead times are assumptions until the client gives real ones. Say so wherever they appear.
- Every number comes from a calculation, never from an LLM.
- Mock portals stay labelled MOCK and must not copy the real sites.
- Do not run the robot on a real portal without the client's written OK and a check of that portal's terms. Real logins go in a secrets store, never in code.
- The dashboard is not part of the pilot. It is quoted separately later.
- Run `python test_logic.py` after any change to the demo's Python files, `python test_ops.py` after any change in `lickles-ops/`, and `.venv/bin/python test_blog.py` after any change in `lickles-blog/`.
- Blog posts go to Blogger as drafts only, and a person at Lickles publishes them. No nutrition figures, health claims, prices, ratings or invented facts. Product links come only from `lickles-blog/brand.md`. The blog tool never reads client data.
- Press drafts are sent by a person at Lickles, never by our tools. Every fact and figure comes from `lickles-press/facts.md`, filled only from what Lickles confirms in writing. Nothing about the deal outcome before the episode airs, and no use of the show's logo, clips or footage. No paid articles made to look like news, fake reviews or fake accounts. Run `.venv/bin/python test_press.py` after any change in `lickles-press/`.
- If the demo's numbers change, update the demo script, deck script, call prep and deck too, because they quote them.
- Deliverables live in `call/`, `for-client/` and `reference/`. Nothing else goes in the project root.
- Writing style: plain words, short sentences, no em dashes.

## Open questions for the client

- What do 1DigitalStack and GobbleCube already give them, and do they use GobbleCube at all?
- Can any portal email a scheduled report, or give API or SFTP access?
- Real batch size, lead time, shelf life, cost per pack and platform margins.
- From the sheets (21 Dec): is the 15% moisture loss added to raw base or not (the Calculator adds it, the plan's Requirements tab does not)? Are prawn crackers a rice chip or a separate base? Is Hot N Spicy seasoning the same as Hot Shrimp, and Chicken Schezwan the same as Schezwan? Do the potato chip recipes hold for rice chips?
- Should the plan's sales share stop at 14 Dec or always use the latest day? What is the raw rice chip stock? Where is finished-pack stock recorded?
- Rolls (22 Dec): how many kg is one physical roll from Paras Printpack? Do both designs on a 2V roll always get the same pouches? Are Wasabi and Puffy Schezwan still printed beside Truffle and Jalapeño (so each takes 2 x its own kg)? Should roll stock already held come off?
- Are the proposed traffic-light thresholds right (trend 20% and 5% down over 7 days, share 5 and 2 points over 14 days)?
- Blinkit stock and POs (22 Dec): is stock cover under 3 days red and under 7 yellow right? Should a PO light up 3 and 7 days before expiry? Which PO status words mean a PO is finished?
- Does Lickles' supplier agreement with Blinkit allow a robot to log in as a portal user? Can they turn on the EDI API for POs?
- Blinkit portal: can a second user be added, how long does a login last, how long is an OTP valid, and will her Workspace allow forwarding the OTP mail to an outside address?
- Which GobbleCube tier are they on, and how did GobbleCube and 1DigitalStack connect to Blinkit?
- One real export each: Blinkit PO, invoice and assortment, and a sales export from Flipkart Minutes and BigBasket.
- Blog (24 Dec): do they have a WordPress site, Medium, LinkedIn company page or Substack they want posts on? Do they sell shrimp and tandoori flavours, with what names and links, and is each pack veg or non-veg? Are New age, Global gourmet and Snack game of India their range names or themes?
- Blog (22 Dec): do they want it, at what price? Who at Lickles reads and publishes each draft? Will they create the blog on their Google account and add Sahil as an author? What are the public links for each product, and the exact product names? Do they already have a website blog?
- Shark Tank (24 Dec): what is the air date and time? What does her contract with the show allow before airing (saying she will appear, giving the date, an embargoed release)? When can the outcome be told? Who at Lickles sends the pitches? Her story, quotes, photos and press contact (the questions are in `lickles-press/facts.md`). For the surge planner: what multiple and how many surge days to plan for, and real batch sizes and lead times.
