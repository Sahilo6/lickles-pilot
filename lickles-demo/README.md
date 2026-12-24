# Quick-commerce ops demo (sample data)

A web app that shows the Lickles pilot on made-up data: a robot fetches yesterday's reports from five mock seller portals, and the app turns them into money at risk, alerts with one-click fixes, a production plan, a what-if for discounts and ads, and six plain-language questions.

## Run it

1. `pip install -r requirements.txt && python -m playwright install chromium`
2. `python generate_data.py` (writes `data/`; same files every run)
3. `python test_logic.py` (23 checks, including the fetch robot against the mock portals and the web API)
4. `python server.py`, then open **http://localhost:8600**. It opens on **Today**.

The server starts the mock portals by itself when the robot first runs. Nothing else needs starting.

## Before a demo

- **Check the starting state.** Today shows **₹3.62 lakh at risk in 18 alerts**, with the badge *Sample data · sales to 17 Dec*. If it shows ₹2.33 lakh, the fetch has already run: reset.
- **Reset** without restarting: Fetch → "Runs this session and reset" → "Reset the demo to before the fetch", or `curl -X POST localhost:8600/api/reset`. Restarting the server also resets everything, because the demo state lives in memory.
- **Share your whole screen** if you tick "Show the browser while it works": the robot opens its own Chrome window. Rehearse this once; it is the least tested path.
- The full click-by-click script is `../call/Lickles_Demo_Script.pdf`.

## If something goes wrong

- **The robot fails:** on the Fetch tab, drag the five files from `data/day_91/` onto "Or add files by hand". Same result.
- **The page looks stuck:** reload it. Nothing is lost.
- **"Address already in use":** an old server is still running. Stop it with Ctrl+C in its terminal, or `lsof -ti tcp:8600 | xargs kill`, then start again.
- **The web app won't start at all:** the older Streamlit version runs with `streamlit run app.py` (same numbers, plainer screens, port 8501).

## Safety and data

- All data is synthetic. `data/_truth.csv` holds the simulated true demand for checking only; the app never reads it.
- The portals in `mock_portal.py` are local mock copies, clearly labelled MOCK, not the real sites. Their logins are fake.
- The server listens on 127.0.0.1 only, so nobody else on the network can open it.

## Backup link (optional, Streamlit version)

The web app is meant to run on your laptop: the robot needs a local browser. For a link you can open from any machine, deploy the Streamlit version to Streamlit Community Cloud (about 10 minutes):

1. Push this folder to a new **public** GitHub repo (synthetic data only):
   ```
   git init && git add . && git commit -m "Ops demo on sample data"
   gh repo create qc-ops-demo --public --source . --push
   ```
2. share.streamlit.io → sign in with GitHub → **Create app** → the repo, branch `main`, file `app.py` → **Deploy**.
3. The cloud copy has no browser for the robot, so its Fetch tab shows an error. Use the sidebar upload there instead.

## What's where

| File | What it does |
|---|---|
| `server.py` | The web app (FastAPI on port 8600): a small API over the modules below, plus the page in `web/`. Holds the demo state in memory |
| `web/` | The front end: `index.html`, `app.css`, `app.js` (plain HTML, CSS and JS, no build step), Figtree font in `web/assets/fonts/` |
| `generate_data.py` | 8 SKUs × 5 platforms × 4 cities × 91 days: stock, POs, search rank, ads, discounts, planted stories, five messy portal layouts |
| `normalize.py` | One reader per portal, returns one clean table plus a data-health report |
| `logic.py` | Alerts, morning message, 14-day demand estimate, production suggestion, Excel workbook |
| `drivers.py` | What moves sales (search rank, discount, ads, festivals), unit economics, what-if, best moves |
| `ask.py` | The six questions, each answered by running the query shown under it (DuckDB, in memory) |
| `mock_portal.py` | Five mock seller portals: login, OTP to a fake inbox, date picker, CSV download |
| `fetcher.py` | The fetch robot (Playwright): logs in, reads the OTP, picks dates, downloads |
| `runtime/` | Scratch space for the robot: downloaded files and the fake OTP inbox. Safe to delete while the app is stopped |
| `app.py` | The older Streamlit version, kept as a fallback |
| `test_logic.py` | Acceptance checks |
| `PRODUCT.md`, `DESIGN.md` | Who the app is for, and its design system (colours, type, motion), recorded from the built app |
