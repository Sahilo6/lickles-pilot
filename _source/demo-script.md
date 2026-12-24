# Lickles demo: run sheet

Everything on screen is made-up sample data: 8 of their flavours, 5 platforms, 4 cities, 90 days. The seller portals in the demo are mock copies on your laptop, clearly labelled. Say both things first, every time.

---

## Before the call (10 minutes)

1. Open Terminal and run `cd ~/Desktop/Lickles/lickles-demo && python3 server.py`, then open **http://localhost:8600** in Chrome. It opens on **Today**: the ask box on top, the big red total under it.
2. **Share your whole screen**, not just the browser tab. The robot opens its own Chrome window and they need to see it. Zoom the browser so the red total and the first alert fit on screen together.
3. Do one full dry run with the script below. Then reset: **Fetch** tab → **Runs this session and reset** → **Reset the demo to before the fetch**. No restart needed. Or in Terminal: `curl -X POST localhost:8600/api/reset`.
4. Have Lickles_Proposal_Deck.pptx (in the same call folder) open. The demo starts from slide 10, near the end of the deck. Keep page 1 of the call prep on a second screen or your phone. This sheet is backup.

**Check the starting state:** Today should show **₹3.62 lakh at risk, 18 alerts**, with the badge *Sample data · sales to 17 Dec*. That is the stale view before the robot runs. After the fetch the app has 18 Dec and shows the view for Sat 19 Dec. The numbers below are the after-fetch numbers.

---

## The 4-minute script

**0:00 to 0:20. Set it up.** (Today, before the fetch)
"This is sample data I made up to look like your business: eight of your flavours, five platforms, four cities, ninety days. None of it is real. What is real is the mess: every portal exports different columns, date formats and product codes. Right now this screen only has data up to the 17th, so it's worried about 18 things. Let's get yesterday's files." Click the **Fetch** tab.

**0:20 to 1:00. The robot fetches yesterday.** (Fetch tab)
Tick **Show the browser while it works**, leave the date on 18 Dec, click **Fetch now**.
A Chrome window opens and works through the five portals: login, login code, date, download.
"Since I don't have access to your portals yet, these are mock copies on my laptop, with the same steps: login, the OTP email, the date picker, the download. The robot is the real thing. With your OK it runs on your real portals every morning at 7, and where a portal can email a scheduled report we use that instead."
Each portal ticks green as it finishes. Point at **5 of 5 portals fetched and checked** and the **Downloaded and checked** table. A note pops up bottom right: *Data in through 18 Dec. 5 alerts need action.* Click **See today** (in the green bar or the note).

Optional, 20 seconds: tick **Simulate: Zepto changed its export**, untick every portal except Zepto, and fetch again. Zepto's row goes red: *missing column 'soh'. The portal may have changed its export layout.* "That's what happens when a portal changes. You're told straight away, and the other four still go through." Untick the box afterwards.

**1:00 to 1:50. The aha moment.** (Today)
Stay quiet for two seconds and let them watch. The red total counts down from ₹3.62 lakh to **₹2.33 lakh in 5 alerts**, a chip says *−₹1,28,710 since before the fetch*, and the rows whose numbers changed light up (red where it got worse).
"Yesterday's files show 14 shelves got restocked, so those alerts closed by themselves. What's left is what still needs a person." Top row: *Peri Peri Makhana, Blinkit, Bengaluru. Out of stock 3 days; hidden from search (was #1); ads still running, ₹2,400 spent on an empty shelf.*
"Your best seller in your biggest city has been out of stock for three days. It's dropped out of search, and you're still paying for ads that send people to an empty shelf. Meanwhile 1,400 units sit in your warehouse, and PO BLK-2291 that would have fixed it was due on the 15th and never left."

**Pause. Ask: "How would you find this out today, and when?"** Let them talk.

Rows 2 and 3: *Truffle rice chips batch B-0917, 600 units, 24 days of shelf life left* ("too short-dated for the platforms now, so push it somewhere or discount it") and *Instamart Mumbai PO IM-2307 expires in 2 days, appointment not booked* ("book the slot today or lose a 480-unit order").

Optional, 20 seconds: click **Mark slot booked** on the Schezwan row. The total counts down again to **₹1.85 lakh**, that row drops off, and the next one slides up. "Your team acts from here, the list re-ranks itself, and every change is logged." You can also click **Pause ads** and **Mark BLK-2291 shipped** on the Peri Peri row: it stays on the list, because the shelf is still empty, but its action now says the stock is on its way. The **Alerts** tab shows all alerts, every open PO's status and the change log.

**1:50 to 2:30. From sales to production.** (Production tab)
Butter Garlic: *Make 2 batches (3,000 units), start by 22 Dec. Selling about 252 a day and rising, 8 days of total cover.* Wasabi chips: *Do not produce, 55 days of stock.*
"Butter Garlic is selling faster every week and you have 8 days of stock. A batch takes 5 days, so start by the 22nd. Wasabi chips have almost two months, so don't make any. And one detail matters: days when an item was out of stock are left out, because zero sales then doesn't mean zero demand."

**2:30 to 3:40. What grows sales.** (Grow sales tab)
"Last time you said if your product is at the top of search, it sells. Here it is, measured." Point at the bar chart and the four numbers above it:
- *In the top 2 search results: +46% sales.*
- *5 days after a stockout: −16% sales.* "A stockout costs you twice: the days you're out, and the week after while you climb back up the search results."

The **What if** panel opens on the best move it found: *Butter Garlic, Blinkit, Delhi NCR, ads ₹500 a day.* "From #3 to #1, 23 units a day to 43, and about ₹270 more profit a day after paying for the ads. Every ₹1 of ads brings about ₹5 of sales; it needs ₹3.3 just to break even, so this one pays. And it's Butter Garlic, which we're already short of, so pushing it means those two batches really do have to start on the 22nd."

Then pick **Peri Peri Makhana, Blinkit, Mumbai** in the three boxes (ads are already at ₹0 there) and drag the discount to 10%. "A 10% discount sells about 7 more packs a day but makes about ₹70 less a day at your margins. That's the kind of call this is for." Point at the one-pack breakdown, then **Cost to make one pack** and **Platform margin**: "If makhana prices go up, or you renegotiate a platform's margin, change it here and see what it does."

**3:40 to 4:00. Ask, and the honest close.** (Today, the box at the top)
Click **Today**, then the red question chip *Are we paying for ads on products that are out of stock?* The answer appears right under the box: "₹2,400 of ads in the last 7 days ran while the product was out of stock, mostly Peri Peri Makhana on Blinkit, Bengaluru." Click **Show the query behind this answer**. "Every number comes from a query on your data, never from the AI guessing."
"Batch sizes, costs, margins and shelf-life rules here are my guesses, and the effects are planted in the sample data. With your real files, we start with the daily view and alerts running on your numbers, and I check the estimates against your past sales." Then close, with the browser still up: the close line is on page 1 of the call prep and in slide 10's notes.

---

## If they ask

**"Is this our data?"** No. All made up, built to look like their products.

**"Why did the number drop after the fetch?"** Before the fetch the app only knew stock up to the 17th, so 14 shelves looked like they were about to run out. Yesterday's files show they were restocked, so those alerts closed by themselves. That's the point of fresh data every morning: fewer false alarms, and the real ones on top.

**"So it logs into Blinkit for us?"** Not yet. The robot works; the portals here are mock copies. On their portals it needs their OK, a check of each portal's terms, and a way to receive the login code (a shared inbox, or the robot pings someone on WhatsApp). Scheduled email reports come first wherever a portal offers them.

**"Where does search position come from?"** From a rank tracker. Ask if 1DigitalStack or GobbleCube can export it; otherwise a daily check of the search results for their keywords.

**"Is the +46% real?"** It's from the sample data, where the true effects were planted, and the model found them (the "How sure is this" box shows planted vs found). On their data it gives their own number, and before a big spend we test it in one city against a similar city.

**"Will it change our ads or prices by itself?"** No. It recommends; their team or their ads agency makes the change.

**"Where do the cost and margin numbers come from?"** Assumptions. Ask for their cost per pack, freight and each platform's margin. Those go straight into the profit maths.

**"What's the 60-day rule?"** A setting for the minimum shelf life platforms accept. Public guides disagree (anything from 30% of shelf life to 90+ days), so ask them what each platform enforces.

---

## Plan B: the app won't start or the screen share fails

Go to deck slide 4 (the morning message) and slide 5 (search position chart) and say:

"I won't show you a dashboard on fake numbers. This message is what lands on your phone every morning, built from your own files. Send me one export from each portal and I'll show you this same message on your real data within three working days."

If you need the full message to read out:

```
Morning summary, Sat 19 Dec (sample data)

Sold yesterday: 1,276 units, ₹1.56 lakh across 5 platforms

Needs action today
1. OUT OF STOCK 3 days: Peri Peri Makhana, Blinkit, Bengaluru.
   Hidden from search; ads still running, ₹2,400 spent on an empty shelf.
   1,400 units in warehouse. PO BLK-2291 was due 15 Dec, not dispatched.
   About ₹16,600 in sales lost so far.
2. NEAR EXPIRY: Truffle Rice Chips, batch B-0917, 600 units,
   24 days of shelf life left.
3. PO AT RISK: Instamart, Mumbai, Schezwan Chips, PO IM-2307,
   480 units, expires in 2 days, appointment not booked.

This week's production
- Butter Garlic Makhana: make 2 batches (3,000 units), start by 22 Dec
- Peri Peri Makhana: make 2 batches (3,000 units), start by 24 Dec
- Wasabi Rice Chips: do not produce, 55 days of stock
```

If the robot fails but the app runs: on the Fetch tab, drag the five files from `lickles-demo/data/day_91` onto **Or add files by hand**. Same result.

If the app looks frozen mid-demo: reload the page. Nothing is lost, the state lives in the server.

If the new app won't start: the older version runs with `streamlit run app.py` in the same folder, same numbers, plainer screens.

---

## What's real and what isn't

| Real, working today | Sample, mock or assumed |
|---|---|
| The fetch robot: login, login code, dates, download, checks | The portals it logs into (mock copies) |
| Reading five different export layouts, dates and city names | All sales, stock, PO, rank, ads and discount numbers |
| The alert rules, ranking by ₹ at risk, PO status editing with a log | Which POs are late (planted for the story) |
| Leaving stockout days out of the demand estimate | Batch size, lead time, shelf life, the 60-day platform rule |
| The model that measures search, discount, ads and festival effects | The effects themselves (planted, then recovered) |
| The profit maths and break-even ROAS | Cost per pack, freight, platform margins |
| Each Ask answer comes from the query shown | Typing any question (needs the LLM layer, later phase) |
