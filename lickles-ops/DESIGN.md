# Design notes for Lickles ops

The look comes from `lickles-demo/DESIGN.md`: the same dark green header, the same chili, turmeric and leaf colours, the same pills. Read that file first. This file lists only what differs.

## What differs from the demo

- **Red is not only for money.** The demo keeps red for money at risk. The client asked for red, yellow and green on quantities and production calls, so this app uses all three as traffic lights.
- **Every colour carries a word.** "Buy now", "Buy for February", "Covered", "Rising", "Falling", "On plan". The page reads the same in black and white and for a colour-blind reader.
- **Grey means no figure.** A line with no stock entered is grey with "No stock figure". It is never shown as green.
- **Numbers use Indian grouping.** 2,10,000, not 210,000. Weights are in kg to one decimal.
- **System fonts.** No font files, no CDN. The page is three files.

## The traffic-light rules

They live in `engine/status.py` and are shown in the legend on every tab.

| Light | Red | Yellow | Green |
|---|---|---|---|
| Materials and rolls | Stock does not cover January | Covers January, not February | Covers both months |
| Pouches against the PI | Short, or the SKU is not in the PI | Units above 85% of the PI's pouches | Spare |
| Sales trend, last 7 days against the 7 before | 20% down or worse | 5% to 20% down | Otherwise |
| Production call, share of the last 14 days against the plan's share | More than 5 points apart | More than 2 points apart | Within 2 points |
| Blinkit stock for the Shark Tank surge | Stock left by the air date does not cover the first surge day | Covers the first day, not the whole surge | Covers every surge day |

The trend, production-call and surge numbers (5 times normal sales for 3 days, stock at Blinkit 3 days before airing) are proposed. The client has not confirmed them.

## Words on the page

Plain words, short sentences, no em dashes. Say what the reader should do. A MOCK portal is always tagged MOCK. A number the app could not check is marked "Not checked", never left looking verified.

## Structure of the page

- **Today comes first.** Staff open the app to learn what needs doing, not to read a report. The Today page lists one line per area, red first, each linking to the table where it is acted on. The sheet check is one of those lines, not the opening page.
- **Tab order follows the day:** Today, Sales, Plan, Materials, Fetch, Sheet check. Labels shorten below 1240 px, and below 720 px the tabs move to a bar at the bottom with an icon and a short word each, so every tab and the current one stay in view.
- **Setup is folded away.** Login code routes, the AWS panel and the reset sit in one closed section on Portal fetch. Anything that throws data away asks first, in the page, with Cancel focused.
- **One table per job.** Materials has one order table with the stock column editable, not an order list and a stock list side by side.
- **Status stripes** on a table row are a 4 px inset on the name cell, always with a pill word in the row. Grey rows have no stripe. Boxes that need attention use a full border, never a bar down one side.

