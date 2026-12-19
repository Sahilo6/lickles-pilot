# Cost optimisation for Lickles: what exists, what to build

Research done 18 Dec 2026. Most quick-commerce cost numbers online come from agencies and vendors, so each one below is marked **reliable** or **anecdotal**. None of the platforms publish their margins, ad prices or penalty terms. Every number here gets replaced by Lickles' own contract figures before anyone makes a real decision.

**The short version**

- The useful cost models for a brand this size are simple ones:
  - **Where the money from one pack goes**, plus a break-even ad return.
  - **Moving ad money** to where it earns most, with a hard rule never to advertise an empty shelf.
  - **Batch sizing** that weighs running out against stock expiring.
- **The big tools** (Meta Robyn, Google Meridian) need one to two years of weekly data. Lickles won't have that yet.
- **GobbleCube and 1DigitalStack already optimise ads.** GobbleCube now also runs a free incubator for emerging D2C brands, which is a real overlap risk.
- **The gap nobody fills** is profit per product × platform × city using Lickles' own costs, tied to stock, expiry and production.

---

## 1. Where the money goes

One pack of Peri Peri makhana on Blinkit, using the demo's assumptions. These are the same numbers as the one-pack breakdown in the demo app (Grow sales → What if), where cost to make and platform margin can be changed live:

- MRP ₹130
- Platform margin (28%, assumed): −₹36.4
- Cost to make (assumed): −₹48
- Freight (assumed): −₹6
- **Profit per pack: about ₹39.6**

So ads only pay for themselves if every ₹1 of ads brings at least **₹3.3 of sales**: selling price ÷ profit per pack, the break-even ROAS (return on ad spend). A 10% discount cuts profit per pack to about ₹30, so it has to sell a lot more just to stand still.

The costs that don't show on that line, and where each one bites:

- **Ad spend:** clicks on Blinkit, Zepto and Instamart, which cost more at peak hours and during festivals.
- **Discounts:** who funds them matters. Brand-funded, platform-funded and shared discounts have very different economics. (zane.marketing)
- **Stockouts:** lost sales, plus a lower search position afterwards. The demo measures this at about 16% lower sales for 5 days after a stockout.
- **Expiry write-off:** stock that falls under a platform's minimum shelf life can't be sent in. FSSAI requires 30% of shelf life or 45 days left at delivery to the customer, and platforms set stricter inward rules. (pexeta.in, a secondary source)
- **Fill-rate penalties:** often 1 to 2% of the shortfall value. Below about 90% fill rate, platforms cut ranges or POs and drop your search rank, which costs more than the penalty itself. (zane.marketing, **anecdotal**)
- **PO expiry and missed appointments:** a lost order.
- **Working capital:** payment terms plus the safety stock you hold.

---

## 2. The models, in plain terms

### a) Discount and promotion optimisation
Judge a discount on **extra profit against what would have sold anyway**, not on the jump in sales. Raw lift overstates the gain for two reasons:
- **Cannibalisation:** some buyers switch from your other flavours.
- **Pull-forward:** some just buy earlier. A dip in sales after the promo is the sign of it.

The test is simple. Extra units × the lower profit per pack must beat normal units × normal profit per pack.
(competera.ai, tredence.com)

*In the demo:* the **What if** panel on the Grow sales tab runs exactly this test. Pick Peri Peri, Blinkit, Mumbai and drag the discount to 10%: about 7 more packs a day, but about ₹70 less profit a day. The one-pack breakdown under it shows the discount coming straight out of profit per pack.

### b) Ad spend allocation
- **Marketing mix models** fit two effects for each channel:
  - **Carry-over:** an ad keeps working for a few days after it runs.
  - **Diminishing returns:** each extra rupee buys less than the one before.

    An optimiser then moves budget to where the next rupee earns most. Two open-source options:

    - **Meta Robyn** (facebookexperimental.github.io/Robyn).
    - **Google Meridian** (developers.google.com/meridian), which supports city-level data. Per Google's own docs, it trains on up to 2 years of history.

- **Incrementality tests** are the honest check on any of this. Pause or change ads in one or two cities and keep matched cities as the control. Meta's open-source GeoLift does the maths, including how long the test needs to run (github.com/facebookincubator/GeoLift). A quick-commerce founder told Storyboard18 that ad ROAS is guesswork without comparing similar cities with and without campaigns, adjusted for stock.

*In the demo:*

- **Best moves this week** (Grow sales tab). Ads are modelled as buying search position, with diminishing returns. The table tries ₹500 a day of ads and 10% off on every item and ranks them by extra profit a day. The top move is Butter Garlic on Blinkit, Delhi NCR: about ₹270 a day more profit, with every ₹1 of ads bringing about ₹5.1 of sales against a break-even of ₹3.3. Items close to running out are marked "Restock first".
- **Ads on an empty shelf** (Today tab). The top alert shows ₹2,400 of ads spent while Peri Peri was out of stock, with a **Pause ads** button. In the demo it only logs the request. It is the simplest cost saving there is.

### c) Inventory and production
- **Newsvendor model**, the standard answer for perishable batches. Make the quantity where the chance demand stays below it equals Cu ÷ (Cu + Co):
  - **Cu** is what one pack short costs you: lost profit, plus a fill-rate penalty, plus lost rank.
  - **Co** is what one pack too many costs you: cost to make, minus anything you recover from it before it's too short-dated.

    This replaces the flat 25% safety buffer on the demo's Production tab. (en.wikipedia.org/wiki/Newsvendor_model)

- **Allocating finished stock** across platform warehouses: send the next carton to wherever it earns the most expected profit, and send short-dated batches to the fastest sellers first.
- **Safety stock:** one ops playbook suggests 10 to 14 days of cover on fast movers, sized from actual sales rather than PO size. (zane.marketing, **anecdotal**)

---

## 3. Who already sells this

- **GobbleCube** (ex-Blinkit founders)
  - Started as analytics, now does AI ad automation.
  - Says brands leak 25 to 30% of ad budget, for example by advertising in cities with low stock or bidding on keywords where they already rank #1.
  - Has a free "GC Incubator" for emerging D2C brands.
  - (gobblecube.ai blog and homepage)
- **1DigitalStack Reviniti**
  - Rule-based bidding, dayparting (adjusting bids by time of day), auto-pause when out of stock, AI agents.
  - Claims 28% lower cost of sales and 21% sales uplift in 90 days (vendor claim).
  - Has a snack-brand case study. (1digitalstack.ai/platforms/reviniti)
- **ShelfRadar** (managed service: ads, stock, promos) claims ₹31 lakh a year recovered by tuning discounts per city × SKU. **Ladya** is an ads-only bidding agent with a free tier.
- **FilFlo** (PO intake, appointments, FEFO picking, GRN, replenishment) and **Increff** (allocation and replenishment, aimed at larger retailers) are operations tools, not cost optimisers.

**The gap:** each of these optimises ads, or operations, or promos. Hardly any combine discount, ad spend, stock, expiry write-off and production into **profit per product × platform × city using the brand's own costs and batch sizes**. Batch sizing against shelf life isn't in any of them. That is the wedge, and it's the same wedge as the rest of the pitch: their side (the marketplace) vs. your side (warehouse, factory, costs).

---

## 4. What to build, in order

**Pilot (2 weeks): the money-per-pack view plus guardrails**
- **Data needed:** MRP, selling price, each platform's margin, who funds discounts, cost to make, freight, the expected write-off rate, daily ad spend.
- **Method:**
  - Profit per pack (section 1).
  - Break-even ROAS = selling price ÷ profit per pack, measured on selling price, not MRP. Some ad dashboards quote ROAS on MRP, which flatters it.
  - The ads-on-empty-shelf alert.
- **Output:** a profit-per-pack sheet by platform and city, plus the alert in the morning message. The demo's Grow sales screen shows how it could look later as a dashboard. That is not part of the pilot.
- **Pitfall:** platform margins are negotiated and differ by brand, so this only works with their real numbers.

**Month 1 to 2: move ad money, with a stock rule**
- **Method:**
  - Fit a simple diminishing-returns curve per platform × city: extra sales = a × (1 − e^(−spend ÷ b)).
  - Move rupees to where the next rupee's profit is above ₹1.
  - Never spend where the item is out of stock or about to be.
- **Pitfall:** ad money chases demand that was coming anyway, so raw data flatters ads. **Check with a holdout:** pause or change ads in one or two matched cities for 2 weeks.

**Month 2 to 3: batch sizing and stock allocation**
- **Method:** the newsvendor quantity (section 2c), using Cu and Co from their real numbers. Then the greedy allocation of finished stock to platform warehouses.
- **Pitfalls:**
  - Demand on out-of-stock days is under-recorded, which the demo already handles: its production plan leaves those days out.
  - With only a few months of data, show ranges, not single numbers.

**Not yet:** full marketing mix models (Robyn, Meridian) until there's a year or more of weekly data.

---

## 5. Numbers you can use as assumptions

| Number | Value | How much to trust it |
|---|---|---|
| FMCG company margin on QC, biscuits/snacks | 13 to 15%; premium 20 to 22%; fell 3 to 5 points in 3 to 6 months; peak-hour ad cost doubled | **Reliable** for big FMCG (Economic Times, Dec 2025, executives quoted). Not a small D2C brand. |
| Platform margin / commission | 18 to 25% | **Anecdotal** (consultant FAQ); other sources say terms are unpublished and conflicting |
| Cost per click | Blinkit ₹4 to 18 (~₹9), Zepto ₹6 to 22 (~₹12), Instamart ₹3 to 15 (~₹8); 2026 agency range ₹4 to 25 | **Anecdotal**, agency data, partly from Jan 2024 |
| Festive ad price rise | Up to 35%; CPM up 20 to 40% | Press citing industry estimates |
| ROAS and ad budget | 3 to 5x ROAS; ads 8 to 15% of GMV | **Weak**, agency marketing |
| ROAS by time of day (one test) | 0x to 3.08x across slots | One vendor case study |
| Fill-rate penalty | 1 to 2% of shortfall value; 95%+ expected | **Anecdotal** |
| Minimum shelf life on arrival at platforms | Blinkit 90 to 120 days; Zepto / Instamart ~60% of total life; another guide says 75 to 80% | **Conflicting** blog guides. Ask the client. |
| FSSAI rule at delivery to customer | 30% of shelf life or 45 days | Regulatory, read through a secondary source |

The demo's break-even ROAS of about 3.3x (shown under the what-if) sits inside the 3 to 5x range agencies quote. That's a sanity check, not proof.

---

## 6. On the call

**Say:** "The tools you have optimise the marketplace side, mostly ads. I'd add the part that uses your own costs: profit per pack per platform and city, a break-even ad return, never advertising an empty shelf, and later, batch sizes that weigh running out against stock expiring."

**Ask:**
- What does a pack cost you to make, and what's the freight to each platform?
- What margin does each platform take? Who funds the discounts: you, the platform, or both?
- Are you on GobbleCube's incubator or a free plan? What does 1DigitalStack's team already do on ads?
- What minimum shelf life does each platform accept on arrival, and how much stock did you write off last quarter?
- What fill rate does each platform expect, and have you been penalised?

**Show** (if costs come up during the demo):
- Grow sales → What if. Change **Cost to make one pack** or **Platform margin** and the profit per pack and break-even move with it.
- Then **Best moves**, the ranked list of where ads or a discount earn the most.
- Say clearly that the costs are assumptions until she shares hers.

**Don't promise:** a percentage saving. Every vendor quotes one; you haven't seen their numbers.

---

## Sources

- Promotion ROI and cannibalisation: https://competera.ai/resources/articles/retail-promotion-optimization ; https://tredence.com/blog/trade-promotion-optimization-how-global-cpgs-separate-true-incrementality-from-lift-and-cannibalization
- Discount funding on QC: https://zane.marketing/quick-commerce-promotion-architecture-discount-ladder/
- Meta Robyn: https://facebookexperimental.github.io/Robyn/docs/features/
- Google Meridian: https://developers.google.com/meridian/docs/basics/meridian-introduction ; https://support.google.com/analytics/answer/17025764
- GeoLift: https://github.com/facebookincubator/GeoLift/blob/main/vignettes/GeoLift_Walkthrough.md
- QC ad costs and incrementality: https://storyboard18.com/how-it-works/quick-commerce-ad-costs-soar-as-brands-fight-for-festive-visibility-ws-lo-113914.htm
- Newsvendor model: https://en.wikipedia.org/wiki/Newsvendor_model
- Shelf-life rules: https://pexeta.in/blog/quick-commerce-shelf-life-rules-rejections ; https://blooprint.in/blog/quick-commerce-listing-guide ; https://qbitecommerce.com/blinkit-vs-zepto-vs-instamart-best-quick-commerce-fmcg-brand
- Stockout and fill-rate costs: https://zane.marketing/stockout-cost-marketplace-india
- Platform terms and hidden costs: https://www.lemondots.ai/blog/blinkit-listing-fee ; https://amoghsachdev.com/faq
- Ad benchmarks: https://shelfradar.ai/blog/quick-commerce-ad-benchmarks-india-2026 ; https://blooprint.in/blog/quick-commerce-ads-guide ; https://zarooriretail.com/blinkit-advertising
- FMCG margins on QC: https://economictimes.indiatimes.com/industry/cons-products/fmcg/quick-commerce-gets-costlier-for-fmcg-as-ad-spends-erode-margins/articleshow/126127636.cms
- GobbleCube: https://gobblecube.ai/blog/our-next-chapter-we-made-analytics-simple-now-were-simplifying-growth-for-brands ; https://gobblecube.ai/
- 1DigitalStack Reviniti: https://1digitalstack.ai/platforms/reviniti
- ShelfRadar and Ladya: https://shelfradar.ai/blog/quick-commerce-ad-tools-india-2026
- FilFlo: https://filflo.in/product ; Increff: https://www.increff.com/solution/allocation-and-replenishment ; Pacvue via NeuGenM: https://neugenm.ai/shelf
