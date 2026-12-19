# Lickles: quick-commerce ops pilot

Start here. This file tells Claude Code (or a person) what this project is, where things are, and the rules to follow.

## What this is

Lickles is an Indian healthy-snack brand (roasted makhana and brown rice chips) selling on Blinkit, Swiggy Instamart, Zepto, Flipkart Minutes and BB Now. Today someone downloads a CSV from each seller portal every day and pastes it into a master tracker.

Sahil is offering them a paid 2-week pilot (₹20,000): one combined daily view, three alerts (out of stock, near expiry, PO at risk) and a weekly production suggestion, running in an AWS account in the client's name: an upload page, one plain results page and a morning message.

This folder holds the sales-call material and a working demo on made-up data. It is not the pilot itself.

## Status (19 Dec 2026)

- Done: demo web app, pitch deck (9 slides), call prep, demo script, cost-optimisation research.
- Not started: the pilot build. It needs one real export from each portal and a copy of their tracker.
- Written 19 Dec 2026: Part B of `_source/PROMPT.md`, the follow-up build plan, in `_source/build-plan.md`. Decisions behind it in `docs/adr/`.
- Decided 19 Dec 2026: the pilot runs on AWS, not a Google Sheet. The deck is updated (slide 7 is a new five-stage AWS architecture). Call prep, build plan and demo spec still say Google; the list is in `docs/adr/builder-notes.html`.

## Which file to read

| File | What it covers |
|---|---|
| `_source/PROMPT.md` | The original brief: client, first-call notes, what was asked for |
| `_source/build-plan.md` | Part B: the build plan after the call. Phases, effort, prices, ingestion, data model, forecasting, LLM layer, operations, risks |
| `docs/adr/index_adr.html` | Architecture decisions as HTML pages with diagrams (start here; every page links from it): automating data ingestion on AWS (including the pilot), numbers never from an LLM, ₹ valued at MRP. Older pages are in `docs/adr/replaced/`. Client pages carry no code references or open fixes; those are in `docs/adr/builder-notes.html` |
| `_source/call-prep.md` | Positioning, discovery questions, objections, pilot offer, simple architecture |
| `_source/demo-spec.md` | Build spec for the demo. Section 12 describes the current web app |
| `_source/demo-script.md` | The 4-minute click-by-click script |
| `_source/cost-optimisation.md` | Research on discounts, ad spend and batch sizing |
| `_source/README.md` | How to rebuild the PDFs and the deck |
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

## How the demo fits together

1. `generate_data.py` writes the made-up data (fixed seed, same files every run).
2. `fetcher.py` is a Playwright robot that logs into the mock portals in `mock_portal.py` and downloads each report.
3. `normalize.py` reads five different file layouts into one clean table and rejects bad files.
4. `logic.py` (alerts, demand, production) and `drivers.py` (search rank, ads, discounts, profit per pack) do the maths.
5. `ask.py` answers six fixed questions by running the query shown under each (DuckDB, in memory, on the same tables). A test checks each query against a separate pandas calculation.
6. `server.py` (FastAPI) serves all of it to the plain HTML, CSS and JS page in `web/`. `app.py` is an older Streamlit fallback.

There is no database server, no LLM and no API key in the demo. DuckDB runs inside the Python process.

## Rules

- All data is synthetic. Keep it labelled as sample data, and never invent Lickles numbers, customers or results.
- Costs, margins, batch sizes and lead times are assumptions until the client gives real ones. Say so wherever they appear.
- Every number comes from a calculation, never from an LLM.
- Mock portals stay labelled MOCK and must not copy the real sites.
- Do not run the robot on a real portal without the client's written OK and a check of that portal's terms. Real logins go in a secrets store, never in code.
- The dashboard is not part of the pilot. It is quoted separately later.
- Run `python test_logic.py` after any change to the Python files.
- If the demo's numbers change, update the script, call prep and deck too, because they quote them.
- Writing style: plain words, short sentences, no em dashes.

## Open questions for the client

- What do 1DigitalStack and GobbleCube already give them, and do they use GobbleCube at all?
- Can any portal email a scheduled report, or give API or SFTP access?
- Real batch size, lead time, shelf life, cost per pack and platform margins.
