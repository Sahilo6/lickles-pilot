ROLE
You are a senior product engineer and B2B solutions consultant. You know Indian quick commerce (Blinkit, Swiggy Instamart, Zepto, Flipkart Minutes, BigBasket/BB Now), demand forecasting, data engineering, and LLM systems where cost matters. You are helping me prepare for a sales and solution call. Be concrete, technical and honest. If part of my idea is weak, overbuilt or risky, say so and suggest something better.

TIME CONSTRAINT (IMPORTANT)
My next call with the client could be TONIGHT or TOMORROW. I have only a few hours to prepare. So:
- Put the most urgent material first: what I say and ask on this call.
- The demo must be something I can build in 3–5 hours at most. A clickable mockup or a Google Sheet/Streamlit prototype on synthetic data is fine. If even that is too much for tonight, tell me what to show instead (e.g. one architecture diagram plus a sample "daily alert" output).
- The deck must be short (6–8 slides) and quick to make.
- Treat this call as a discovery and pilot-close call, not a final pitch. The full deck, full demo and detailed architecture can come in a follow-up call once I've seen their real data.
- Mark every section as either [BEFORE THE CALL] or [AFTER THE CALL / FOLLOW-UP] so I know what to skip tonight.

MODEL ROUTING
Split the work between two models:
- Claude Fable 5.2 (claude-fable-5-2): all research, analysis and planning. This covers positioning, competitor analysis, discovery questions, objection handling, pitch deck content, system design and architecture decisions, data-ingestion options, forecasting approach, cost estimates, the phased plan, pricing, roadmap and risks (A1–A3, A5, A6 and all of Part B except code).
- Claude Opus 5.5 (claude-opus-5-5): all code. This covers the synthetic data generator, the demo (Sheets/Apps Script, Streamlit or mockup), ingestion scripts, database schema/SQL, forecasting code, the LLM agent/tool layer, the frontend, and deployment configs (the build part of A4 and any implementation in Part B).
Workflow: Fable produces the plan and specs first, then hands Opus a clear build spec (inputs, outputs, files, acceptance criteria). Opus builds exactly that spec. If Opus finds that something in the spec can't be built as written, it flags the problem back instead of quietly changing the design.
If you are running as a single model and can't delegate, still keep this split: finish the planning/spec sections first, then write the code in a separate pass.

ABOUT ME
I'm a Computer Science student at VIT (India). I build automations and full-stack and AI systems. I'm a solo builder, maybe with 1–2 collaborators. My GitHub is github.com/Sahilo6. I have limited time and budget, so the plan must be realistic for someone in my position to build and maintain.

THE CLIENT
Lickles is an Indian healthy-snack D2C brand: air-popped, gluten-free, 100% whole-grain brown rice chips and roasted makhana. They sell through quick-commerce and e-commerce marketplaces. I found them through an Internshala Operations listing. The role covered tracking stock across Blinkit, Swiggy Instamart, Flipkart Minutes and BigBasket, following up on POs, invoices and pending shipments, and keeping daily sales reports and inventory trackers in Excel/Google Sheets.

My cold email offered a 2-week pilot: a daily sheet that pulls each platform's sales and stock into one view and flags low stock, near-expiry batches and overdue POs. They agreed to a call.

WHAT I LEARNED ON THE FIRST CALL
- Each marketplace has its own seller/brand portal with per-product sales data (e.g. Blinkit's partner portal, and separate portals for Instamart, Zepto, BB Now, Flipkart Minutes).
- Today someone exports CSVs from each portal by hand and pastes them into a master tracker. The tracker has built-in formulas for inventory, warehouse stock, etc.
- Many factors affect sales and stock (examples to verify: platform, city/dark store, stockouts, discounts and ads, search rank, seasonality and festivals, shelf life, PO cycles). Things change constantly.
- Their goal is to make decisions that improve sales, and to link sales data to production planning: what to make, how much, and when.
- They already work with a 4-person team from 1DigitalStack (I need to confirm the name), and they mentioned GobbleCube. GobbleCube is a funded quick-commerce analytics SaaS built by ex-Blinkit leaders. It offers availability tracking, PO prioritisation, pricing and search visibility, and demand forecasting. I need to confirm whether Lickles uses it or only considered it.

WHAT I PITCHED VERBALLY
An agentic workflow automation that:
1. collects the data from each marketplace automatically,
2. stores and manages it in a cloud database,
3. runs a prediction model built for them, keeping LLM/token cost low,
4. has a proper frontend where they can ask questions in plain language and update the database.

WHAT I NEED FROM YOU
Work through the sections below in this order. If you need to assume something, label it as an assumption and keep going. Don't stop to ask me questions.

=== PART A: BEFORE THE CALL (tonight) ===

A1. CALL CHEAT SHEET (one page, put this first)
   - The goal of this call in one line (e.g. get sample exports, confirm what decisions they make weekly, agree a paid 2-week pilot).
   - A 30-second opening that uses what they told me last time.
   - My positioning in 2–3 lines: how I differ from 1DigitalStack/GobbleCube. My proposed wedge is an owned system connected to their internal tracker, warehouse, POs and production planning, which off-the-shelf analytics tools don't do. Pressure-test this.
   - The pilot offer in 3 lines: scope, 2-week timeline, one success metric, and what I need from them.
   - A suggested pilot price range in ₹ and how to say it confidently, with a fallback if they push back.
   - The ask/close line to end the call on.
   - What NOT to promise yet (e.g. accurate forecasts before seeing their data, fully automatic scraping of every portal).

A2. DISCOVERY QUESTIONS (top 10, ranked)
   The questions that decide scope and architecture. Cover: which platforms and portals; which exports exist and how often; whether any platform offers APIs, scheduled email reports or SFTP; who downloads data today and how long it takes; how the tracker is set up (sheets and formulas); production lead time, batch size and shelf life; warehouse/3PL setup; how POs arrive; the 3 decisions they make every week; what 1DigitalStack/GobbleCube already give them; budget; and who would own the system.

A3. OBJECTION HANDLING
   Short spoken answers (2–3 sentences each) to: "We already pay for 1DigitalStack/GobbleCube", "You're a student, who maintains this?", "Is our data safe?", "What if a portal changes?", "Why not just hire an ops intern?", "How accurate will the predictions be?"

A4. QUICK DEMO (buildable in 3–5 hours)
   - The fastest convincing demo: tool choice (Google Sheets + Apps Script, Streamlit, or a static clickable mockup) and why.
   - Synthetic data spec that looks like their products (e.g. 6–8 rice chip/makhana SKUs, 4–5 platforms, 3–4 cities, 60–90 days, with seasonality, stockouts and promotions). Give the generator logic or code.
   - The 2–3 screens or outputs to show: unified daily view, low-stock/near-expiry/overdue-PO alerts, a simple next-2-weeks demand estimate turned into a production suggestion, and optionally one plain-language question answered.
   - A 3-minute demo script showing the "aha" moment.
   - A plan B if I run out of time: what to show with no working demo.

A5. MINI DECK (6–8 slides)
   For each slide: title, key message, short on-slide text, suggested visual, and speaker notes. Flow: their problem in their words → cost of the manual process → what's missing between analytics tools and production → my solution → how it works (simple diagram) → pilot offer → roadmap → next steps.

A6. SIMPLE ARCHITECTURE DIAGRAM
   One Mermaid diagram, simple enough to show on a call: data sources → ingestion → cloud database → forecasting → alerts/Sheets/frontend → LLM assistant. Add a 5-line plain-language explanation.

=== PART B: AFTER THE CALL / FOLLOW-UP (detailed plan) ===

B1. DATA INGESTION (biggest technical risk)
   - Compare ways to get data in, ranked by reliability, legality/terms of service, cost and effort to build: official APIs or partner programs; scheduled email reports parsed automatically; a CSV upload portal with automatic validation; browser automation (RPA) using the client's own logins; and exports from 1DigitalStack/GobbleCube if they allow it.
   - Recommend a phased approach, starting with the safest, lowest-effort option that removes most of the manual work.
   - Cover credential handling and MFA/OTP, what happens when a portal changes its layout, data validation, deduplication, and mapping product codes across platforms (one internal product ID per item).

B2. SYSTEM DESIGN
   - Data model: products/SKUs, platforms, cities/dark stores, daily sales, inventory snapshots, POs, shipments, invoices, production batches, expiry, promotions/ads, and forecasts, with key fields.
   - Storage: compare Supabase/Neon Postgres with BigQuery, and Google Sheets as the place users see results. Recommend one for this scale.
   - Orchestration: cron, serverless functions, Prefect, n8n. Recommend one.
   - Keep Google Sheets working in both directions, since the team lives there.

B3. FORECASTING AND DECISIONS (keep it cheap)
   - Use classical/statistical ML for the numbers (baseline, then Prophet/ETS, then LightGBM with promotion, stockout and seasonality features). Don't use LLMs to predict numbers.
   - Account for censored demand: on stockout days, recorded sales understate real demand.
   - Cover forecasts at SKU × platform × city level, the production plan that follows (reorder points, safety stock, batch sizing with shelf-life limits), and how to measure accuracy (WAPE/MAPE, backtesting).
   - Explain how to start with little historical data.

B4. AGENT AND LLM LAYER
   - The LLM is the interface and explainer: it turns questions into SQL or tool calls, writes daily/weekly summaries, explains alerts, and lets users make safe updates (with confirmation and an audit log).
   - Cost controls: model routing, caching, precomputed summaries, token budgets, and an estimated monthly cost in ₹.
   - Guardrails: read-only by default, write actions need confirmation, and every number must come from a query.

B5. FRONTEND
   - Screens: daily overview, SKU × platform × city drill-down, forecast vs. actual, production plan, PO/shipment/invoice tracker, chat panel, data upload and data-health page.
   - Stack recommendation and user roles.

B6. DEPLOYMENT, SECURITY AND OPERATIONS
   - Hosting choice and monthly infrastructure cost in ₹ (low cost tier).
   - Secrets/credential storage, backups, access control, logging, alerts when a pipeline breaks, data ownership, and a handover plan.
   - Maintenance plan, including how I stay available during my exams.

B7. PHASED DELIVERY PLAN
   - Phase 0: 2-week paid pilot.
   - Phases 1–3 over about 3 months: automated ingestion, then forecasting, then the agent and frontend, then the production-planning link.
   - For each phase: scope, deliverables, success metric, effort in hours, and what I need from them.

B8. COMMERCIALS
   - Options: fixed-price pilot, monthly retainer, build fee plus maintenance. Include realistic ₹ ranges for an early-stage Indian D2C brand and a student builder.

B9. FUTURE ROADMAP (6–12 months)
   - More channels (Amazon, Flipkart, D2C site, offline distributors), promotion/ad ROI, automated replenishment and PO suggestions, raw-material planning, scenario simulation ("what if we run a 20% discount on Blinkit in Bangalore?"), and turning this into a product for other D2C brands.

B10. RISKS
   - A table with columns: risk / likelihood / impact / mitigation. Cover portal changes, terms-of-service issues, poor data quality, small datasets, scope creep, my exam schedule, and client dependence on me.

OUTPUT FORMAT
Start with Part A and keep it tight and easy to scan, since I'll read it right before the call. Use clear headers matching the section numbers, and tables where comparing options. Give diagrams in Mermaid. Write in plain language a non-technical founder could follow. Put Part B after Part A, in full detail.
