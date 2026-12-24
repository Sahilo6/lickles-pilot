# Lickles: build plan after the call (Part B)

[AFTER THE CALL / FOLLOW-UP]. Written 19 Dec 2026. This is Part B of `_source/PROMPT.md`.
It builds on the decisions in `docs/adr/` (ADR-0001 to ADR-0003) and never contradicts the deck or `call-prep.md`.

Read B7 (phases) and B8 (money) first if you only have ten minutes.

Every effort figure is in Sahil's hours. Every ₹ figure is a range for an early-stage Indian D2C brand and a
student builder. Anything that depends on the client's answers says which discovery question (Q1–Q10 in `call-prep.md` A2) decides it.

---

## The plan on one page

| Phase | When (earliest) | What the client gets | Effort | Price |
|---|---|---|---|---|
| **0. Pilot** | 2 weeks from the day the exports arrive (aim: Tue 22 Dec) | Combined daily view in their Sheet, three alerts, weekly production suggestion for the top 5 SKUs, morning message | about 40 h | ₹20,000 (fixed) |
| **1. No downloading** | Jan, after the results review | Scheduled email reports read automatically; then the fetch robot, one portal at a time | about 45 h | ₹25,000–35,000 |
| **2. Profit per pack** | Feb | A tested forecast per SKU, ads and discounts judged on their own costs, one city test | about 50 h | ₹30,000–40,000 |
| **3. Production link** | May (no deliveries during Mar–Apr exams) | Batch size weighed against expiry, a reorder point per SKU; a dashboard if they want it | about 35 h + 40 h dashboard | ₹20,000–25,000 + ₹25,000–35,000 |
| **Running it** | From the end of the pilot | Daily runs watched, layout changes fixed, small changes | about 5 h a month | ₹10,000–15,000 a month |

```mermaid
flowchart LR
    P[Pilot: file drop, Sheet, 3 alerts] --> M1[Phase 1: email reports, then the robot]
    M1 --> M2[Phase 2: forecast and profit per pack]
    M2 --> M3[Phase 3: batch size vs expiry, dashboard]
    M3 --> L[Later: typed questions, more channels]
```

Each phase is priced only after the one before it shows results (deck slide 9 notes: "Do not price months 1 to 3 tonight").

---

## B1. Data ingestion (the biggest technical risk)

### The ways to get data in, ranked

| Rank | Option | Reliability | Terms of service | Cost | Effort | Verdict |
|---|---|---|---|---|---|---|
| 1 | **Official API, partner program or SFTP** | High | Clean | Usually free for the brand | Low to medium | Take it wherever a portal offers it. Assume none until Q9 says otherwise. The Blinkit brand portal has no public API for brand sales data |
| 2 | **Scheduled email reports, read automatically** | High | Clean: the portal sends them | Free | Low | **Phase 1, step 1.** Covers every portal that can email a scheduled report (Q9) |
| 3 | **Combined export from 1DigitalStack or GobbleCube** | High | Depends on their contract | Free if allowed | Low | Ask (Q1, Q9). If they already send one combined export, the pilot gets smaller and better (`call-prep.md` A1) |
| 4 | **Drive drop folder with automatic checks** | Medium: a person still downloads | Clean | Free | Low | **The pilot.** No passwords leave the client |
| 5 | **Fetch robot (browser automation) on the client's own logins** | Medium: breaks when a page changes | Grey: needs the client's written OK and a check of each portal's terms | Close to zero to run | Medium to high | **Phase 1, step 2**, for portals with no email report, one at a time (ADR-0003) |

### Phased approach (ADR-0003)

1. **Pilot:** the client's team downloads as today and drops the files in a Drive folder they own.
2. **Phase 1, step 1:** turn on scheduled email reports. A Gmail filter labels them; a script saves the attachment into the same drop folder.
3. **Phase 1, step 2:** the robot handles the portals left, one at a time. It also saves into the same drop folder.

The drop folder is the contract. Whatever puts a file there (a person, an email, the robot), everything
after it stays the same. That is why each stage can be switched on alone, and why a failed robot run
falls back to a person dropping the file by hand.

### Credentials and OTP

- The pilot needs no portal password at all.
- The robot's logins live in a secrets store (AWS Parameter Store SecureString, encrypted), in the client's
  account. Never in code, a Sheet, an email or a chat.
- Each portal login is a user the client creates for the robot, if the portal allows extra users. Then the
  client can switch it off without touching anyone else's login.
- OTP, in order of preference:
  1. The portal offers an authenticator app (TOTP): the robot reads the code from the stored secret. Ask.
  2. The OTP goes to a shared ops inbox: the robot reads it through the Gmail API with read-only access to that one label.
  3. The OTP goes to a phone: the robot pings a person on WhatsApp and waits up to 15 minutes for the reply (ADR-0003, "wait for callback").
- If no code arrives in time, that portal is skipped for the day and the morning message says "Zepto: please drop today's file by hand".

### When a portal changes its layout

- Every file is checked against the expected columns for that portal before anything is used.
- A changed or missing column means the file is **rejected**, never half-read. The other portals still go through.
- The morning message and the file-health tab say which file, which column, and what to do.
- The fix is a one-line change to that portal's column map (`PORTALS` in `lickles-demo/normalize.py`), usually under an hour.
- The robot's page steps (`PORTAL_STEPS` in `fetcher.py`) break the same way. A failed step is reported with a screenshot.

### Validation, deduplication and product codes

| Check | What happens |
|---|---|
| Unknown portal (no identifying column) | File rejected |
| Missing column | File rejected, column named |
| Date that doesn't parse | Row counted as bad, reported. More than 2% bad rows rejects the file |
| Number that doesn't parse (blank, "1,200", "N/A") | **Commas removed first. Blank stock stays empty, never 0**: a blank must not raise a false "out of stock" (review finding 3, `normalize.py:165-167`) |
| Product code not in the SKU map | Row held back, code listed on the health tab, owner adds it to the map |
| City not in the city map | Row kept under its raw name, listed on the health tab |
| Same day, product, platform and city twice **within one file** (for example Mumbai and Thane, both mapped to Mumbai) | **Units added up**, not dropped (review finding 2, `normalize.py:188`) |
| Same day, product, platform and city **across files** | The newer file wins (a re-download replaces the old one) |
| A file already seen (same content) | Skipped, using a hash of the file |

**One internal product ID per item.** A `sku_map` tab holds one row per Lickles product, with each
platform's code beside it (Blinkit item ID, Instamart SKU code, Zepto SKU ID, Flipkart FSN, BB SKU).
The client owns this tab. A new listing on a platform means one new cell.

**Dark stores.** If a portal reports by dark store, not city (Q3), rows are added up to city level for the
alerts. Dark-store detail is kept for later, because availability by dark store is where 1DigitalStack and GobbleCube are strong.

---

## B2. System design

### Data model

Fields in **bold** are keys. The pilot keeps these as tabs in one Google Sheet. The same tables move to Postgres unchanged when the Sheet gets too small.

| Table | Key fields |
|---|---|
| `products` | **internal_code**, name, mrp, pack_size_g, shelf_life_days, batch_size, lead_time_days, cost_to_make (Phase 2) |
| `platform_codes` | **platform, platform_code** → internal_code |
| `locations` | **platform, city**, dark_store (if reported) |
| `daily_sales` | **date, internal_code, platform, city**, units, sales_value, closing_stock, source_file_id |
| `warehouse_batches` | **batch_id**, internal_code, qty, mfg_date, expiry_date, location, snapshot_date |
| `purchase_orders` | **po_id**, platform, city, internal_code, qty, po_date, expected_delivery, po_expiry, status, appointment_at |
| `shipments` | **shipment_id**, po_id, dispatched_at, qty, delivered_at, accepted_qty |
| `invoices` | **invoice_no**, po_id, amount, issued_at, paid_at |
| `production_batches` | **batch_id**, internal_code, qty, start_date, ready_date, status |
| `promotions_ads` | **date, internal_code, platform, city**, discount_pct, discount_funded_by, ad_spend, search_rank |
| `platform_terms` | **platform**, margin_pct, min_shelf_life_days, freight_per_unit |
| `forecasts` | **run_date, internal_code, platform, city, target_date**, units, method, model_version |
| `files_ingested` | **file_id**, name, platform, received_at, source (drop / email / robot), rows, status, error, content_hash |
| `audit_log` | **at**, who, table, record, field, old_value, new_value |

```mermaid
erDiagram
    products ||--o{ platform_codes : "listed as"
    products ||--o{ daily_sales : "sold"
    products ||--o{ warehouse_batches : "stored"
    products ||--o{ production_batches : "made"
    purchase_orders ||--o{ shipments : "fulfilled by"
    purchase_orders ||--o| invoices : "billed by"
    files_ingested ||--o{ daily_sales : "loaded"
    products ||--o{ forecasts : "forecast"
```

### Storage

| Option | Fits this size? | Cost | The client can open it? | Writes (PO status) | Verdict |
|---|---|---|---|---|---|
| **Google Sheets** | Yes. 5 platforms × 4 cities × about 8 SKUs × 365 days is about 60,000 rows a year, far inside the 10 million cell limit | ₹0 | Yes, it's their tool | Easy | **Pilot and Phase 1** (old plan; the pilot now runs on AWS, ADR-0003) |
| **Neon Postgres** (serverless) | Yes, for years | Free tier; scales to zero when idle | Through the Sheet or a dashboard | Easy, transactional | **When the Sheet gets too small** |
| Supabase Postgres | Yes | Free tier, but free projects pause after a week idle | Through its table editor | Easy | Fine alternative. Neon chosen because it scales to zero without pausing the project |
| BigQuery | Far more than needed | Free tier covers it | Through Connected Sheets or Looker Studio | Awkward for row updates | Rejected: built for big analytics, clumsy for PO status edits |

**When to move off the Sheet:** dark-store rows multiply the row count by 10–50; the daily script nears
Apps Script's 6-minute limit; or two people edit the combined table at once. The tables above move as they are.

### Orchestration

- **Pilot and Phase 1 step 1:** Google Apps Script with a time trigger (daily, 9:30 am) and a Gmail trigger. Free, inside the client's account.
- **Phase 1 step 2 onward:** EventBridge Scheduler + AWS Step Functions + Lambda, in an AWS account in the client's name (ADR-0003). Step Functions waits for OTPs, runs the portals in parallel and retries each one.
- **Rejected:** cron on a small server (pays all day for minutes of work), n8n and Prefect (need an always-on host or a paid plan), GitHub Actions cron (best-effort timing). Reasons in ADR-0003.

### Google Sheets in both directions

The team lives in their tracker, so the Sheet is both the input and the output.

| Direction | How |
|---|---|
| Out: numbers into their tracker | The script writes to its own tabs (`Combined`, `Alerts`, `Production`). Their tracker reads them with formulas. **The script never edits their own tabs or formulas** |
| In: the team's updates | A `PO status` tab with a dropdown per PO (Not dispatched / Appointment booked / Dispatched / Delivered). The next run reads it, the alerts re-rank, and every change goes into `audit_log` |
| In: masters | `sku_map`, `platform_terms`, `products` are tabs the owner edits. The script checks them and flags anything missing |
| Safety | Script tabs are protected (only the script and the owner can edit). Sheet version history is the undo button |

```mermaid
flowchart LR
    A[Drop folder in their Drive] --> B[Apps Script: check, clean, combine]
    W[Their tabs: warehouse batches, POs] --> B
    B --> C[Combined table tab]
    C --> D[Alerts and production tabs]
    D --> E[Their tracker formulas]
    D --> F[Morning message by email]
    U[PO status tab, edited by the team] --> B
```

**The pilot code.** The checks and calculations in `lickles-demo/` (Python) are the reference. The pilot ports
the parts it needs (the five readers, three alerts and the production suggestion) to Apps Script. On the client's first
real files, both versions run on the same input, and the outputs must match row for row before the pilot goes live.

---

## B3. Forecasting and decisions (cheap and explainable)

### The ladder: climb a step only when it beats the one below on their data

| Step | Method | When | Why |
|---|---|---|---|
| 0 | **Weekday average over the last 4 weeks, in-stock days only** (what the demo does, `logic.py:278`) | Pilot | Explainable in one sentence, needs only 4 weeks of data |
| 1 | Seasonal naive (same weekday last week) | Pilot, as the yardstick | Every other method must beat it, or it is not used |
| 2 | Exponential smoothing (ETS) per SKU | Phase 2, with 3+ months of history | Picks up trend; cheap; `statsforecast` runs in seconds |
| 3 | **LightGBM**, one model across all series, with weekday, festival, discount, ad spend, search rank, stockout and lag features | Phase 2, only if it beats step 2 in the backtest | Learns promotions and festivals across products. Prophet is skipped: it needs long history and is slow |

No LLM ever predicts a number (ADR-0001).

### Censored demand

On a stockout day, sales show what was on the shelf, not what people wanted.

- **Now:** sold-out days are left out of the averages (`logic.py:286`), and lost sales on those days are
  estimated from the in-stock rate (`logic.py:348`).
- **Phase 2:** sold-out days become a lower bound, not a value: the model learns from in-stock days, and
  stockout days only tell it "demand was at least this much".
- The **post-stockout dip** (sales stay low for days while search rank recovers; −16% on the sample data) is
  measured on their data, because it changes how much a stockout really costs.

### Level of detail

- Forecast at **SKU × platform × city** for alerts and dispatch.
- Production decides at **SKU** level. Sum the detailed forecasts and compare with a direct SKU-level forecast.
  Use whichever backtests better.
- With little history, forecast the SKU total and split it using each platform-city's recent share. Shares are steadier than units.

### From forecast to production

For each SKU, every week:

| Quantity | Formula |
|---|---|
| Demand over the lead time | daily forecast × lead_time_days |
| Safety stock | z × (daily forecast error) × √lead_time_days, with z = 1.65 (about 95% of weeks covered). Error comes from the backtest |
| Reorder point | demand over the lead time + safety stock |
| Make now? | yes if stock available (platform + usable warehouse + in production) is under the reorder point |
| **Most that can sell before expiry** | daily forecast × (shelf_life_days − platform minimum shelf life on arrival − days in transit) |
| Batch quantity | enough whole batches to cover the gap, **capped by the line above** |

The last two lines are the production link nobody else has. A batch bigger than what sells inside the shelf-life
window becomes a write-off, however cheap the bigger batch is per pack.

### Measuring accuracy

- **WAPE** (total absolute error ÷ total actual units), weekly, per SKU. MAPE is shown too, but WAPE leads:
  MAPE breaks on slow sellers with near-zero days.
- **Rolling backtest:** stand at four past dates, forecast the next 14 days from there, compare with what happened.
- **Bias:** does it run high or low? Under-forecasting causes stockouts; over-forecasting causes expiry.
- The client sees the error per top SKU from week 2 of the pilot (`call-prep.md` A3, "How accurate will the predictions be?").
- Never quote an accuracy number before it is measured on their data.

### Starting with little history

- Ask how far back each portal lets you download (Q3), and pull all of it in week 1 of the pilot.
- Pool across series: one model for all SKUs learns weekday and festival effects from all of them at once.
- Hold the method at step 0 or 1 until the backtest says otherwise. A simple method that is right is better than a clever one that isn't.

---

## B4. Agent and LLM layer (later phase, after the numbers are proven)

### What the LLM does, and what it never does

| Does | Never does |
|---|---|
| Turns a typed question into a query over approved views | Predicts or estimates a number |
| Writes the sentence around the query result | Writes a number that is not in the query result |
| Writes the daily and weekly summaries from precomputed tables | Writes to a table without a person confirming |
| Explains an alert ("why is this ₹94,241?") by quoting the calculation | Touches marketplace prices, ads or POs |
| Proposes an update ("mark PO IM-2307 slot booked"), shown for one-click confirmation | Sees raw portal files or logins |

### Tools it gets

- `run_query(sql)`: read-only database role, approved views only, row limit, timeout.
- `get_alerts(date)`, `explain_alert(id)`, `get_production_plan(week)`: return precomputed results.
- `propose_update(table, id, field, value)`: returns a confirmation card. Only a person's click writes, and the write goes to `audit_log`.

### Guardrails

- Read-only by default. Writes only through `propose_update`, and only after a person confirms.
- Every number in an answer must appear in a tool result. A code check compares the numbers in the
  sentence with the query output. If one doesn't match, the answer is not shown.
- The query that produced an answer is shown and is the one that ran (fixes review finding 1, ADR-0001).

### Cost controls

- **Model routing:** a small model (Claude Haiku 5.5) for the query and the sentence. A bigger one (Claude
  Sonnet 5.5) only when the small one fails a check.
- **Prompt caching:** the schema and examples are the same every time, so they are cached and read at a fraction of the price.
- **Precomputed summaries:** the morning message is built from tables, so the LLM only writes sentences around fixed numbers.
- **Fixed questions first:** the six demo questions run without any LLM. The LLM is only for new questions.
- **Token budget per question**, and a monthly cap on the API key.

### Estimated monthly cost

Assume 30 questions a day, about 900 a month. Each takes two calls (write the query, write the answer),
about 10,000 tokens in and 2,000 out per question, so 9 million in and 1.8 million out a month.

| Model | Price per million tokens (in / out) | Monthly cost |
|---|---|---|
| Claude Haiku 5.5 | $0.10 / $0.50 | about $1.80, **about ₹160** |
| Claude Sonnet 5.5 | $2 / $10 | about $36, about ₹3,200 |

Prices are Anthropic's list prices as of Nov 2026; check them again before quoting. With caching and Haiku
for nearly every question, plan on **under ₹500 a month**. Benchmark two or three models on 30 of the
client's real questions before choosing, and pick the cheapest one that answers all of them correctly.

---

## B5. Frontend

### Order of build

1. **Pilot:** no new frontend. Their Sheet plus the morning message.
2. **Phase 3, read-only dashboard: Looker Studio** on the same Sheet or Postgres. Free, inside their Google
   account, no code to host, shareable with a link.
3. **Only if they need to act from the screen or type questions:** a small web app, grown from the demo
   (FastAPI + plain HTML/JS, `lickles-demo/server.py` and `web/`), on Lambda behind the client's login.

### Screens

| Screen | First version | Source |
|---|---|---|
| Daily overview (money at risk, top alerts, sold yesterday) | Looker Studio | Alerts and combined tables |
| SKU × platform × city drill-down | Looker Studio | `daily_sales` |
| Forecast vs actual, with the error per SKU | Looker Studio | `forecasts`, `daily_sales` |
| Production plan | Sheet tab, then Looker Studio | Production table |
| PO, shipment and invoice tracker | Sheet tab with dropdowns | `purchase_orders`, `shipments`, `invoices` |
| Data upload and data health | Sheet tab: each file, its check result, unknown codes | `files_ingested` |
| Chat panel | Web app only | B4 |

### Roles

| Role | Can |
|---|---|
| Owner (founder) | Everything, including access and masters |
| Ops | Update PO and dispatch status, drop files, read everything |
| Viewer | Read only |
| Builder (Sahil) | Edit scripts and logic. Access the owner can remove in one click |

---

## B6. Deployment, security and operations

### Hosting and monthly cost

| Part | Where | Monthly cost |
|---|---|---|
| Pilot: Sheet, Drive folder, Apps Script, email | Client's Google account | ₹0 |
| Phase 1: robot, Step Functions, Lambda, S3, Parameter Store | AWS account in the client's name, Mumbai region | close to ₹0, inside the free tiers (ADR-0003). Budget ₹500 for safety |
| Database, if needed | Neon free tier | ₹0 |
| Dashboard | Looker Studio | ₹0 |
| LLM, if added | Anthropic API | under ₹500 at the volume in B4 |

An AWS budget alert at ₹500 a month emails the owner and Sahil.

### Secrets, access and ownership

- Everything is created in the client's name: the Google Drive folder, Sheet and script, the AWS account and the database.
- **Sahil gets access, never ownership**: an editor on the Drive folder; an AWS role with MFA. No root login, no shared passwords.
- Portal logins and API keys go only in Parameter Store SecureString (AWS) or Script Properties (Apps Script). Never in code, a Sheet or a chat.
- An NDA is signed before the first file arrives (`call-prep.md` A3).
- If the engagement ends, the owner removes Sahil's access. Everything keeps running.

### Backups, logging and alerts

- **Backups:** Sheet version history (built in), plus a nightly copy of the combined table to a dated CSV in
  Drive (and S3 from Phase 1). 90 days kept.
- **Run log:** every run writes one row (time, files found, files rejected, alerts raised, time taken) to a `Run log` tab.
- **Alerts when something breaks:**
  - By 9:45 am, a file is missing for a portal → the morning message names it.
  - A run fails → an email to Sahil and the ops contact.
  - From Phase 1, a CloudWatch alarm on a failed Step Functions run → email.

### Maintenance and exams

- A same-day reply on working days; under an hour for a portal layout change (`call-prep.md` A3).
- **Exam windows are told to the client a month ahead:** mid to late January (CAT-1, Pongal) and March to
  April (CAT-2; the semester ends 1 May). No new delivery is due inside an exam window. During one, the
  promise drops to "running and watched, fixes within one working day".
- **A runbook in their Drive:** how to drop a file by hand, how to read the health tab, what to do when a
  file is rejected. With it, the ops person can keep the morning running for a week without Sahil.
- **A handover note** with the pilot: what runs, where, and how to stop it.
- Optional: a second person who knows the system (a classmate), named to the client, for exam weeks.

---

## B7. Phased delivery plan

### Phase 0. The 2-week paid pilot

Dates: from the day the exports arrive (aim Tue 22 Dec). The two weeks include 25 Dec and 1 Jan, so count
"10 working days" from the start and agree the end date in the pilot note. This week also covers New Year's Eve, likely their busiest snack week.

| | |
|---|---|
| **Scope** | Daily combined view from 5 portals; low-stock, near-expiry and PO-at-risk alerts; weekly production suggestion for the top 5 SKUs; morning message by email |
| **Deliverables** | Drop folder, Sheet tabs (Combined, Alerts, Production, PO status, File health, Run log), the script, the runbook, the handover note, a results review |
| **Success metric** | Tracker update under 10 minutes a day; alerts in the Sheet by 10 am on 9 of 10 working days, **provided the files are in the folder by 9:30** |
| **From them** | One export from each portal, a copy of the tracker, warehouse stock by batch and the PO list, one contact for 15 minutes a day |

| Task | Hours |
|---|---|
| Setup: folder, Sheet, script, access, NDA | 2 |
| Readers for the five real export layouts, SKU map, city map | 8 |
| Checks, reject rules, file health tab (with review findings 2 and 3 fixed) | 3 |
| Combined table, adding up rows, de-duplication | 2 |
| Warehouse batches and PO list from their tracker | 4 |
| Three alerts | 5 |
| Production suggestion, top 5 SKUs | 4 |
| Morning message and the 9:30 am trigger | 2 |
| Parity check against the Python reference on their files | 3 |
| Watching the daily runs, 10 working days | 3.5 |
| Results review and handover note | 3 |
| **Total** | **about 40** |

Week 1: exports in, combined view live. Week 2: alerts and production suggestion live, results review (deck slide 8).

### Phase 1. No downloading (Jan, then Feb)

| | |
|---|---|
| **Scope** | Scheduled email reports for every portal that offers them; then the robot for one portal, then the rest one at a time |
| **Deliverables** | Gmail label and saver script; AWS account in their name; Step Functions run (EventBridge 07:00, portals in parallel, OTP wait, retries); one portal on the robot; runbook updated |
| **Success metric** | On 9 of 10 working days, no person downloads anything for the automated portals |
| **From them** | Q9 answered; written OK per portal for the robot; a robot login per portal if the portal allows extra users; an OTP route |
| **Effort** | Email reports 10 h; AWS setup and Step Functions 15 h; first portal on the robot 12 h; each further portal 4–6 h. **About 45 h** for email reports plus two robot portals |
| **Calendar** | Email reports 5–14 Jan. Robot in February. Nothing new due 15–31 Jan (exams) |

### Phase 2. Profit per pack (Feb, carried into May if needed)

| | |
|---|---|
| **Scope** | Forecast ladder steps 2–3 with a backtest; profit per pack per platform and city from their costs and margins; ads and discounts judged on profit; one city test with a control city |
| **Deliverables** | `forecasts` table and a forecast vs actual tab; profit per pack tab; the what-if (from the demo's Grow sales tab) on their numbers; a one-page test result |
| **Success metric** | The forecast beats seasonal naive on WAPE for the top 5 SKUs; one test run and read |
| **From them** | Cost to make a pack, each platform's margin and freight, who funds discounts, daily ad spend and search rank by city (if exportable) |
| **Effort** | **About 50 h** |
| **Calendar** | February. A city test needs 2 weeks running, so start it by mid-February or move it to May |

### Phase 3. Production link (May)

| | |
|---|---|
| **Scope** | Reorder point and safety stock per SKU; batch size capped by what sells before expiry; raw-material heads-up (optional); dashboard if wanted |
| **Deliverables** | Production tab with reorder points and batch caps; weekly production note; Looker Studio dashboard |
| **Success metric** | No batch planned bigger than what sells inside its shelf-life window; production suggestion followed on most weeks |
| **From them** | Shelf life, minimum shelf life accepted per platform, transit days, last quarter's write-offs |
| **Effort** | About 35 h, plus about 40 h for the dashboard |
| **Calendar** | May. March and April are exam months: running and watched only |

### Typed questions (after Phase 3, if wanted)

The B4 layer. About 30 h. Only after the numbers have been right for a month, and only if
1DigitalStack's chat assistant doesn't already cover what they need.

---

## B8. Commercials

### Options

| Model | How it works | Good for | Watch out |
|---|---|---|---|
| **Fixed-price pilot** | ₹20,000 (range ₹15,000–25,000), half up front, half on hitting the metric | The first two weeks | Fallback is ₹12,000 for two platforms. Never free (`call-prep.md` A1) |
| **Fixed price per phase** | Each phase quoted after the one before shows results | Phases 1–3 | Scope written down before starting. Changes are re-quoted |
| **Monthly retainer for running it** | ₹10,000–15,000 a month: daily runs watched, layout fixes, small changes (about 5 h), servers passed through at cost | From the end of the pilot | Say what is not included: new features, new channels |
| Build fee + maintenance bundled | One price for Phases 1–3 + 6 months of running | Only once trust is built | Too early now. Don't offer before the pilot result |

### Price ranges per phase

| Item | Effort | Price |
|---|---|---|
| Pilot | about 40 h | ₹20,000 |
| Phase 1, no downloading | about 45 h | ₹25,000–35,000 |
| Phase 2, profit per pack | about 50 h | ₹30,000–40,000 |
| Phase 3, production link | about 35 h | ₹20,000–25,000 |
| Dashboard | about 40 h | ₹25,000–35,000 |
| Typed questions | about 30 h | ₹20,000–30,000 |
| Running it | about 5 h a month | ₹10,000–15,000 a month |

That is about ₹500–700 an hour. For comparison, GobbleCube's entry plan is ₹75,000 a month for up to 50 SKUs (`call-prep.md` A1).
A full first year here (pilot, Phases 1–3 without the dashboard, and 12 months of running it) comes to about
₹2.2–3 lakh, roughly three to four months of that plan.

Invoices: one per payment, with what was delivered. Payment terms: within 7 days.

---

## B9. Future roadmap (6–12 months)

| Item | What it adds | Needs |
|---|---|---|
| More channels | Amazon, Flipkart, their D2C site, offline distributors in the same combined table | One reader per channel; mostly scheduled reports or APIs (Amazon and Shopify have proper APIs) |
| Ad and promotion ROI | Each discount or ad run judged on profit per pack, with a control city | Phase 2 data; the client's ad exports |
| Replenishment and PO suggestions | Which dark stores or cities to push stock to, before the platform raises a PO | Dark-store data; fill-rate targets |
| Raw-material planning | Makhana and rice needs from the production plan, with supplier lead times | Recipes (grams per pack), supplier lead times |
| Scenario simulation | "What if 20% off on Blinkit in Bengaluru?" on their real effects, not planted ones | Phase 2 effects measured with tests |
| A product for other D2C brands | The same system for other quick-commerce brands | Only after it has run well for Lickles for 3+ months. Each brand's data in its own account. Their written OK before mentioning Lickles as a reference |

---

## B10. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| A portal changes its export layout | High | Medium | Strict column checks, the file is rejected not half-read, others go through, under an hour to fix (B1) |
| The robot breaks a portal's terms, or the account gets flagged | Medium | High | Email reports first; the robot only with written OK and a terms check, one portal at a time; a separate robot login per portal where possible (ADR-0003) |
| Logins from AWS addresses get extra checks or OTP every time | Medium | Medium | Test one portal before promising "no downloading"; OTP wait built in; fall back to the manual drop |
| Poor data quality (blanks, merged cities, wrong codes) gives false alerts | High at first | High | Fix review findings 2 and 3 before the first real files; health tab; parity check against the Python reference |
| Little history for forecasting | High | Medium | Simple, explainable methods first; pooling; never quote accuracy before the backtest (B3) |
| Scope creep ("can it also do...") | High | Medium | Each phase has written scope and one metric; anything new is re-quoted; the pilot swap rule (production or growth, not both) |
| Exams (mid to late Jan; Mar–Apr) | Certain | Medium | Told a month ahead; no deliveries due in exam windows; runbook so ops can run it alone; optional backup person (B6) |
| The client depends on one student | Medium | High | Everything in their accounts, handover note, runbook, plain code with tests; access removable in one click |
| The pilot runs over Christmas and New Year | Certain | Medium | Count 10 working days; the 10 am target applies when files arrive by 9:30; agree the end date in the pilot note |
| The success metric depends on their team dropping files | Medium | High | "Provided the files are in the folder by 9:30" written into the metric; a reminder at 9:15 if a file is missing |
| 1DigitalStack or GobbleCube already covers the need | Medium | High | Q1 asked first; pivot to their export + warehouse + production if so (`call-prep.md` A1) |
| ₹ at risk looks inflated (valued at MRP) | Medium | Medium | Say "at MRP"; switch to net of platform margin when real terms arrive (ADR-0002) |
