# Lickles ops

The app Lickles asked for on the 21 Dec 2026 call. It runs on their own three workbooks, not on sample data.

Six tabs and a search bar, in this order:

1. **Today** (the page it opens on). How old the sales data is, then one line each for what needs a look, red first: SKUs selling less, pouches short against the PI, materials to buy, SKUs selling off the plan's split, and the sheet check. Each line opens the table where it can be acted on.
2. **Daily sales tracker.** Their SKU by day grid, worked out from the raw sale lines.
3. **Production plan.** Type a packet target, get the split by SKU, cases, January and February. Pouch shortfalls and off-plan SKUs are named in a line under the totals. At the foot, **Shark Tank surge**: type the air date, and it shows extra packets by SKU, Blinkit stock to send before airing, the extra materials to order and pouches against the PI.
4. **Raw material calculator.** Packets in, kilograms out, and one order table where the stock figure can be changed and the order follows.
5. **Portal fetch.** A robot logs in to each portal, downloads the sales report and checks the file before it counts. The live log opens under Fetch now. Login code settings, the AWS panel and the reset sit in a folded **Setup and technical details** section; the reset asks before it runs.
6. **Sheet check.** Drop in any of the three workbooks. Each formula cell is compared with a fresh calculation, and a layout review (**How your sheets are built**) says what in the sheet's build will cause errors later, with a cleaner layout to move to. The other tabs then run on the dropped files. If anything can be fixed, **Fix all** makes corrected copies and saves them to the Desktop.

On a phone the tabs sit in a bar at the bottom.


## Rules for this folder

- `data/` holds the client's real workbooks. Git ignores it. Do not commit it, paste it into a chat, or bake it into the container image.
- Every number on a page comes from `engine/`. The model layer of the search bar only picks which calculation to run.
- The portals are MOCK. The robot must not touch a real portal without the client's written OK and a read of that portal's terms.
- Recipes, stock, case size and target come from the client's cells. The traffic-light thresholds are proposed, not agreed.
- Open sheet questions go to the client. The app shows both figures and does not pick.

## Run it

Python 3.13, from `lickles-ops/`:

```
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python test_ops.py         # 165 checks
.venv/bin/python server.py           # http://localhost:8700
```

The three workbooks must be in `data/real/` as `tracker.xlsx`, `production_plan.xlsx` and `raw_material_calculator.xlsx`.

The app starts with Blinkit sales to 14 Dec, where the plan's Sales tab stops. Press **Fetch now** and the robot brings 15 to 18 Dec from the Blinkit MOCK portal. The tracker, plan and calculator then change. `curl -X POST localhost:8700/api/reset` puts it back.

Set `LICKLES_PASSWORD` to put a password in front of everything (user name `lickles`). The hosted app has had no password since 23 Dec 2026, so the client can open the link directly: anyone with the link can see the data and use every button. To put one back, store `/lickles-ops/LICKLES_PASSWORD` in Parameter Store and restart the task.

## What each file does

| File | What it does |
|---|---|
| `engine/workbooks.py` | Reads the three workbooks: SKUs, raw sale lines, recipes, stock, PI, case size, target |
| `engine/tracker.py` | Raw sale lines to units and revenue per SKU per day. Revenue is MRP GMV minus brand fund, as in their sheet |
| `engine/plan.py` | Sales share, cases per month, the largest-remainder split with their tie rule, ingredients, pouches |
| `engine/materials.py` | The calculator, stock against need, the order list rounded up to 1 kg |
| `engine/surge.py` | The Shark Tank surge planner: units a day over 14 days, surge demand at a multiple, extra packets in whole cases, Blinkit stock left by the air date and what to send |
| `engine/status.py` | The red, yellow, green rules and their thresholds |
| `engine/portal_files.py` | Readers for the Blinkit sales, Stock on Hand and PO files: header row, column names, checks |
| `checks/audit.py` | The formula check. Finds every month block in the tracker itself and tags the findings Fix all can repair. `python -m checks.audit` prints a summary |
| `checks/structure.py` | The layout review: ranges set by hand, numbers typed more than once, dates and constants typed into formulas, raw rows under the report, names that vary, numbers stored as text, merged cells, empty tabs. Counts only; advice is a suggestion. `python -m checks.structure` prints it |
| `checks/correct.py` | Fix all: corrected copies, a change list and a fresh check of the copies |
| `checks/profile_file.py` | Column names, types and filled counts of a portal file, never a value. `python -m checks.profile_file <file>` |
| `sheets.py` | The Sheet check tab: dropped workbooks, the check, Fix all, the Desktop folder and the zip |
| `store.py` | The sale lines the app holds, the file checks and the no-double-counting rule |
| `views.py` | Shapes engine results for each page |
| `search.py` | The search bar's rules: a prompt becomes one calculation |
| `ask_model.py` | Claude on Bedrock picks the calculation when the rules cannot read a prompt |
| `portals/mock.py` | Three MOCK portals. Blinkit: email, OTP, request, wait, download |
| `portals/otp.py` | The three ways to get a login code: forwarded mail, code box, test inbox |
| `portals/robot.py` | The Playwright robot |
| `portals/blinkit.py` | The robot's steps on the real Blinkit portal (`BLINKIT_MODE=real`), with its allow-list |
| `portal_routes.py`, `server.py` | The API and the live fetch log |
| `config.py` | Settings from the environment, `.env`, then Parameter Store |
| `cloud.py` | Private S3 storage, on AWS only |
| `web/` | The page: plain HTML, CSS and JS |
| `test_ops.py` | 165 checks. Every engine number is worked out a second way (pandas and DuckDB) |

## What the page shows while the robot works

- **The robot's own browser.** At each step the robot takes a picture of its browser (email typed, code typed, report requested, report ready). The pictures show beside the live log, and each step in the log has a thumbnail. They are kept in `runtime/shots/` for the last three runs only. `PACE` in `portals/robot.py` holds each screen for 0.9 s so people watching can follow.
- **The OTP mail.** When the robot reads a code from its inbox, the log shows the mail it found: sender, subject, time and code.
- **Where this runs.** In the folded Setup section of Portal fetch, read when the section opens, read live from AWS: the region, the Fargate task, the files in the private bucket, and the names (never the values) of the settings in Parameter Store. It also lists the next steps: the 07:00 schedule, running only when needed, and moving to an account in Lickles' name.

## The fix for the December error

The Sheet check page shows the exact repair under the December error: two formulas with Copy buttons and four steps. Following the steps as written on a copy of the tracker, recalculated in LibreOffice, all 512 December cells equal the raw rows (checked 21 Dec 2026).

## The login code (OTP)

One setting per portal, in the Setup section of the Portal fetch tab (each portal card says which one is in use and has a Change link):

- **Forwarded mail.** A Gmail filter on the account's inbox forwards only the OTP mail to an inbox the robot owns. The robot reads the code over IMAP and deletes the mail. Needs `ROBOT_INBOX_USER` and `ROBOT_INBOX_APP_PASSWORD`.
- **Code box.** The run pauses and a person types the code on the page.
- **Built-in test inbox.** No real email. Offered only while no mailbox is set up.

The robot also keeps its login and reuses it, so a code is needed only when the login ends.

To send the MOCK portal's OTP as a real email, also set `MOCK_SENDER_USER`, `MOCK_SENDER_APP_PASSWORD` and `MOCK_OTP_TO`. The sender must not be the robot's own address, or Gmail may hide the forwarded copy.

Put these in Parameter Store yourself, so no secret passes through a chat:

```
aws ssm put-parameter --region ap-south-1 --type SecureString --name /lickles-ops/ROBOT_INBOX_USER --value 'the-robot@gmail.com'
aws ssm put-parameter --region ap-south-1 --type SecureString --name /lickles-ops/ROBOT_INBOX_APP_PASSWORD --value 'the app password'
```

Locally, the same names go in `lickles-ops/.env` (git ignores it), or run with `LICKLES_SSM_PREFIX=/lickles-ops/`.

## The real Blinkit portal

The client gave written OK on 22 Dec 2026. With `BLINKIT_MODE=real` the robot logs in to partnersbiz.com as **its own portal user**, so her login and inbox are never used. Flipkart Minutes and BigBasket stay MOCK. Each run:

1. Opens Sales with the saved login. If the login has ended: types `BLINKIT_LOGIN_EMAIL`, asks for a code, reads it from the robot's inbox (falls back to the code box), saves the login (`runtime/sessions/blinkit-real.json`, readable by the owner only).
2. Sales: Download Sales Data, dates from the day after the app's last day to yesterday, Request Data.
3. PO Summary: Download Bulk PO Data for orders in the last 30 days.
4. Stock on Hand: Download SOH Data.
5. Waits on Report Requests (every 15 s, up to 10 minutes) for its own new rows, downloads each and hands it to the checks. Sales rows go through the same checks as an upload. Stock and PO files replace the last ones.

**Safety.** It opens only `/login`, `/app/sales`, `/app/soh`, `/app/po` and `/app/report-requests`, and presses only the buttons named in `BUTTONS` in `portals/blinkit.py`. Anything else is refused before the click (Add User, uploads, Google sign-in and so on). The run log ends with every request it sent that was not a plain read. It does not hide that it is a robot. If the portal blocks automated browsers, stop and talk to Blinkit; do not work around it.

**Before the first real run:**

1. Make a Gmail for the robot, turn on 2-step verification, make an app password.
2. The client adds that address under Settings, Users and Permissions (view only, if offered).
3. Put these in `lickles-ops/.env` yourself (names in `.env.example`): `BLINKIT_MODE=real`, `BLINKIT_LOGIN_EMAIL`, `ROBOT_INBOX_USER`, `ROBOT_INBOX_APP_PASSWORD`, and `ROBOT_HEADED=1` to watch the browser. Optional, after the first run's log shows them: `BLINKIT_OTP_FROM`, `BLINKIT_OTP_SUBJECT`.
4. Run `.venv/bin/python server.py`, open Portal fetch, press Fetch now and watch every step.

The page steps were written from the portal's labels on 22 Dec 2026, not from a logged-in robot run, so the first run is a test. When a step cannot find its button or box, the log says which and lists the labels on screen (no numbers, no addresses), which is enough to fix it.

The Stock on Hand and PO readers use the column names on the portal's screens. If a real file names them differently, it is refused with the columns it has. Put one manual download of each in `data/samples/` (git ignores it) and run `.venv/bin/python -m checks.profile_file data/samples/*` to see the columns without any values.

Days of cover and PO expiry lights use proposed thresholds (cover under 3 days red, under 7 yellow; PO expiring within 3 days red, 7 yellow). They are the client's call.

## The search bar

Rules read the prompt first (`search.py`). They know four calculations: sales, plan, materials, order. Each phrase in `EXAMPLES` is tested.

When the rules cannot read a prompt, Claude Haiku on Bedrock picks one of the same four calculations (`ask_model.py`). It is sent the typed prompt, the flavour names and the first and last date of the data. It is never sent sales figures, stock or recipes. What it returns is checked before anything runs. If Bedrock fails, the rules' answer stands.

Not working yet on this AWS account: Bedrock answers "Model use case details have not been submitted for this account". The Anthropic use case form in the Bedrock console has to be filled in once by the account owner. Until then the search bar runs on rules alone.

## On AWS

`deploy/deploy.py` builds the image, copies the workbooks to a private encrypted S3 bucket, starts one ECS Express Mode service in Mumbai (0.5 vCPU, 1 GB, one task, HTTPS). It keeps the last 3 images and 14 days of logs. Docker must be running (`colima start`).

```
.venv/bin/python deploy/deploy.py        # first time, and after any code change
.venv/bin/python deploy/pause.py off     # switch the app off between demos (same address)
.venv/bin/python deploy/pause.py on      # switch it on again, about 2 to 4 minutes
.venv/bin/python deploy/teardown.py      # removes all of it
```

Why 0.5 vCPU and 1 GB: on 21 Dec 2026 a full robot fetch peaked at 352 MB and all 17 browser checks passed at 0.5 vCPU. At 0.25 vCPU a fetch timed out.

Rough monthly cost, from Mumbai list prices on 21 Dec 2026 (an estimate; check it on the bill):

| | On all month | Switched off |
|---|---|---|
| Fargate task, 0.5 vCPU and 1 GB (ARM) | $10.60 | $0 |
| Load balancer (Express Mode, shared) | about $18.50 | $17.45 |
| Public IPv4: 3 on the load balancer, 1 on the task | $14.60 | $10.95 |
| Images (about 3 GB each with LibreOffice, last 3 kept), logs, bucket | about $1 | about $1 |
| **Total** | **about $45** | **about $30** |

It was about $55 at 1 vCPU and 2 GB. The bill to 21 Dec 2026, before credits, was $0.72, all of it covered by AWS credits. The load balancer and its three addresses are the floor while the service exists. Only `teardown.py` takes the bill to zero, and a new deploy after that gets a new address.

Known limits of this first version:

- The sale lines are held in memory. If the task restarts, the app starts again from the workbooks (14 Dec). Fetched files are kept in the bucket under `downloads/`.
- There is one task on purpose. Two tasks would each hold their own copy of the data.
- For a few minutes after a deploy the old and new tasks both answer, so a workbook dropped then can land on the old one. Wait until the deploy has settled (one task running) before dropping sheets.
- Parameter Store is read once at start. After adding the robot's inbox, run `deploy.py` again.
- The daily 07:00 run is not built yet.
- Stock on Hand and PO files are held in memory like the sale lines.
- The real portal runs only on a Mac so far. Moving it to AWS needs the settings in Parameter Store and a few clean runs first.

## The Sheet check tab and Fix all

1. Drop one, two or all three workbooks on the tab (Excel .xlsx; from Google Sheets use File, Download, Microsoft Excel). Each is told apart by its tabs: Blinkit (tracker), Production and By SKU (plan), Calculator and Stock & purchases (calculator). Anything else is refused with the reason.
2. The check runs at once on the dropped files plus the last checked copy of any workbook not dropped. If it cannot read a new file, the last checked copy stays and the page says what stopped it.
3. If a finding can be repaired, the page lists what **Fix all** will do and what it leaves for the client. Fix all never touches the dropped files. It writes corrected copies, a change list and a fresh check of the copies.
4. When the page is open on the machine running the app, the folder goes straight to the Desktop as `Lickles corrected sheets (date time)`. On the hosted app the page offers a zip; Chrome and Edge open the save box on the Desktop, other browsers save to Downloads. Set `LICKLES_NO_DESKTOP=1` to always use the zip.

The dropped files live in `runtime/sheets/current/` (git ignores it). Once one is dropped and the check has read it, the whole app runs on the set: the tracker, plan and calculator tabs, the search bar and the MOCK portal. In detail:

- A dropped tracker shows every day it holds. Nothing is held back for the MOCK fetch, so the fetch finds no new days.
- Without a dropped tracker, the app starts where the plan's Sales tab stops, as before.
- Rows that came in from a fetch or an upload and are not in the workbook are kept, and so is the list of files received.
- Targets, stock and other numbers typed on the plan and calculator tabs are cleared, so the dropped workbooks' own figures show.
- **Back to the starting copies** puts everything back on `data/real/`.
- The set survives a restart. On AWS it is also copied to the private bucket under `sheets/current/` and fetched at start (checked 22 Dec 2026: a dropped tracker came back after a task restart). Fix all needs LibreOffice. The AWS image has LibreOffice Calc (no GUI) since 22 Dec 2026, so Fix all works there too and offers a zip; on the laptop it also saves to the Desktop. Checked 22 Dec 2026 on the live app: about 30 s, 554 cells changed, the re-check of the copies 1,602 cells checked, 0 differ. In a container held to 0.5 vCPU and 1 GB, Fix all peaked at about 210 MB.

What Fix all repairs, wherever the check finds it:

- Tracker, Blinkit tab: any month block (not just December) with formulas under the wrong heading, ranges that end on different rows, or cells that differ from the raw rows. Every cell of that block gets one units or one revenue formula under the right heading, ranges to row 5000. A block that needs no fix is left alone.
- Production plan: packet counts typed again on By SKU, PI YEILD, SKU breakdown and Paired SKUs become links to the Production tab, when the typed number equals the Production tab. A typed number that differs is left as typed and listed. Paired SKUs E5 as text becomes a sum.

What Fix all adds (asked for on 22 Dec 2026, where the client typed "Roll?" in Production!I7): a printed-rolls block on the Production tab, columns H to N. Rolls are "2V" (two designs side by side, the same kg each, as on the Paras Printpack PI of 18 Dec), so each pair in column H (P1, P2, P3) is ordered as 2 x the bigger design's kg, rounded up to a whole kg per design. A SKU with no pair code takes 2 x its own kg. I is the pair's kg, J each design's kg, K rolls once the kg in one roll is typed in H3, L the packets used, M a packet count the client may type for a SKU, N the spare pouches. F3 links PI YEILD!B2 (147 pouches a kg). Row 4 is hidden in their sheet, so the settings sit on row 3. The formula check works the block out again with `engine.plan.roll_pairs`. Fix all skips the block if I6 already holds it, or if the cells it needs hold something. At 2,10,000 packets: P1 656 kg, P2 364, P3 278, Wasabi 386, Schezwan 106, 1,790 kg in all; the corrected files check 1,648 cells, 0 differ.

From the command line, the same thing: `.venv/bin/python -m checks.correct` writes `for-client/corrected-sheets/` from `data/real/`. `LICKLES_DATA=folder .venv/bin/python -m checks.correct --out other-folder` works on any folder holding `tracker.xlsx`, `production_plan.xlsx` and `raw_material_calculator.xlsx`. Git ignores the output because it holds real numbers.

- The change list (`Lickles sheet changes (date).xlsx`) has a Summary tab, written from what was found and changed, and an Every cell tab.
- Not changed, because they are the client's call: moisture loss, prawn base, the Sales tab stopping at 14 Dec, blank stock figures. The calculator's typed copy of the plan stays, because links between two files break in Google Sheets.
- Each file is edited cell by cell inside its XML, so the pivot table, formats and other tabs stay byte for byte the same. Stored results come from a LibreOffice recalculation (`soffice` must be installed), and the files recalculate on open.
- Checked on 21 and 22 Dec 2026: the formula check on the corrected files gives 1,602 cells checked, 0 differ. On 22 Dec a wrong number typed into a November cell was caught as "November: 1 cell differs" and Fix all repaired it. No cell outside the change list differs from the original. A full LibreOffice recalculation equals the stored results. A new target in Production!B3 flows through to By SKU, PI YEILD and SKU breakdown.

## The formula check report

`.venv/bin/python deploy/print_check.py http://localhost:8700` prints the Sheet check page to `for-client/Lickles_Formula_Check.pdf`. Git ignores that file because it holds real numbers.
