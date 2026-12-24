# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary: the Lickles founder or ops head, watching a screen share on a Meet/Zoom call while Sahil drives the app on his laptop. She does not click; she reads what Sahil points at, at screen-share resolution (roughly 1280 to 1440 px wide, often shrunk in a video window).

Later (after a paid pilot): the Lickles ops person who today downloads CSVs from each quick-commerce portal and pastes them into a master tracker, opening a daily view every morning.

## Product Purpose

A sales-call demo of an ops tool for a quick-commerce snack brand. It pulls each marketplace's sales and stock reports (Blinkit, Swiggy Instamart, Zepto, Flipkart Minutes, BB Now) into one view, raises ranked alerts (stockouts with stock sitting in the warehouse, near-expiry batches, POs at risk), suggests what to produce and when, and shows what moves sales (search position, discounts, ads) in profit per pack.

Success for the demo: she leaves the call wanting the paid 2-week pilot. The one moment she should remember: money leaking right now. Peri Peri Makhana is out of stock on Blinkit in Bengaluru, hidden from search, with ₹2,400 of ads still running on an empty shelf, while 1,400 units sit in the warehouse.

## Positioning

The marketplace analytics tools she knows (1DigitalStack, GobbleCube) look outward at shelf, search and ads. This joins the marketplace side to her own side: warehouse stock, batches and expiry, POs, production, and her own costs, so every number is in rupees and every alert says what to do.

## Operating Context

- Live on a call, alongside the proposal deck (call/Lickles_Proposal_Deck.pptx) and a 4-minute run sheet (call/Lickles_Demo_Script.pdf).
- Runs locally on Sahil's Mac. Mock portals run on localhost; a Playwright robot logs in (password + OTP from a fake inbox), downloads, and checks each file.
- Flow on the call: fetch from portals, then alerts, then production plan, then grow sales, then ask.

## Capabilities and Constraints

- Python logic already built and tested (18 tests): normalize.py, logic.py, drivers.py, ask.py, fetcher.py, mock_portal.py, generate_data.py. The UI must reuse them; no numbers change.
- The Streamlit app (app.py) stays as a fallback.
- All data is synthetic (seed 42): 8 SKUs, 5 platforms, 4 cities, 19 Sep to 18 Dec 2026. "Today" is 19 Dec after the fetch.
- No LLM in the demo; "Ask" answers six fixed questions and shows the query.
- Mock portals must be labelled MOCK and never imitate the real sites.

## Brand Commitments

- Match the pitch deck: palette "Leaf and Chili" (dark leaf 17352B, chili E0482B, leaf 2F7D5B, turmeric F2B33D, pale leaf EEF3EF, sage CFDDD4, grey-green 66756E). Confirmed by Sahil.
- Product name on screen: not invented; the deck calls it a pilot proposal for Lickles.
- Writing: plain, no em dashes, the client's words (stock, PO, batch, dark store, search rank).

## Evidence on Hand

- Synthetic data in lickles-demo/data (labelled sample everywhere it appears).
- No real Lickles data, customers, testimonials or benchmarks. Do not invent any.

## Product Principles

1. Every alert is in rupees and ends in an action.
2. Show the source: every number traces to a file or a query.
3. Sample data is always labelled as sample.
4. Readable over a screen share: large numbers, few things per screen, the important one first.
