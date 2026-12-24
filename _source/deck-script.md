# Lickles deck script

The words for each slide of call/Lickles_Proposal_Deck.pptx, in order, with timings. Rehearse it once out loud. On the call, use presenter view and page 1 of the call prep; this script is what you practised, not something to read from.

**How to read it.** Lines in quotes are said. **[Do]** is an action. **Ask** means stop talking and wait for the answer. **Move on** is the line that takes you to the next slide. The whole run is about 30 minutes, with the live demo last (slide 10) and the close after it; the 15-minute version is at the end.

**Before you start.** Deck in presenter view on slide 1. Chrome on http://localhost:8600, demo reset (₹3.62 lakh, 18 alerts). Share the whole screen, not one window. Page 1 of the call prep on your phone.

---

## Slide 1 · What you told me (0:00 to 3:00)

**Goal:** agree the plan for the call, then get them correcting your picture of their business.

"Thanks for making time again. Last time you told me someone downloads CSVs from each portal, Blinkit, Instamart, Zepto and the rest, and pastes them into your master tracker, and that what you really want is to go from those sales numbers to what to produce, how much and when. I've kept today simple. I have a few questions so I scope this properly, a four-minute demo on made-up data that looks like your products, and then what I can offer you. How long do we have?"

**[Do]** If they say under 20 minutes, switch to the 15-minute version at the end of this script.

"This is what I took away. Five portals on the left. Every day someone downloads five different files and pastes them into your tracker, fixing whatever broke. And the goal at the bottom: use that data to decide what to make, how much and when."

**Ask:** "Did I get anything wrong?"

Let them talk. Every correction is free discovery. Listen for: which platforms are really live, who does the downloading, Excel or Google Sheets.

**Move on:** "Let me show you what I think that costs."

## Slide 2 · What the manual process costs (3:00 to 5:00)

**Goal:** their real number for the daily work, and a recent example of finding a problem too late.

"I guessed about an hour a day. Is that about right?"

**[Do]** Say their number out loud: "So about [their number] a day." That becomes the baseline for measuring the first step.

"The hour isn't really the cost, though. It's the decisions made late. Here's how it goes in the sample data. Day 1, Peri Peri sells out on Blinkit in Bengaluru. Day 2, it drops out of search and the ads keep running. Day 3, someone spots it while updating the tracker. That one gap is about ₹16,600 of lost sales plus ₹2,400 of ads on an empty shelf. Made-up numbers, but you'll recognise the pattern."

**Ask:** "When did you last find out about a stockout or a missed PO too late?"

**Move on:** "You already have tools for some of this, so let me be clear where I fit."

## Slide 3 · The gap nobody fills (5:00 to 13:00)

**Goal:** the discovery questions. This slide stays up while you ask them. Questions 1 and 2 are the ones that matter most.

"On the left is the marketplace side: shelf, search rank, ads, availability. Tools like 1DigitalStack and GobbleCube are good at that, and I'm not trying to replace them. On the right is your side: warehouse stock, batches and expiry dates, POs, and the production call. Today that lives in a spreadsheet, with a person copying and pasting in between."

**Ask, question 1:** "What do 1DigitalStack and GobbleCube actually give you today, and what do you still do by hand?" Follow up: "Do you pay for GobbleCube, or did you only look at it?" and "If 1DigitalStack has a combined dashboard, why is the pasting still happening?"

Their answer decides where we start:
- "We don't really use them for that": the top row of slide 8.
- "1DigitalStack sends us one combined export": "Then the start gets smaller and better. I take that export plus your warehouse and PO data and go straight to alerts and production."
- "GobbleCube plans our production": "Can you show me what it gives you?" Then lead with warehouse batches and expiry, which it doesn't hold.

**Ask, question 2:** "What are the three decisions you make every week from this data?" If they need a prompt: how much of each flavour to make, which PO to dispatch first, where to run a discount.

Then, as time allows (full wording in section 3 of the call prep):
3. "Which platforms are live, and which reports do you download from each?"
4. "Can you share one export from each portal and a copy of the tracker, even with the numbers changed?"
5. "Who does the downloading, how long does it take, and what goes wrong?"
6. "How do POs reach you on each platform, and where do you track dispatch and slots?"
7. "What's the batch size, the lead time, and the shelf life? Do platforms reject short-dated stock?"
8. "Where does finished stock sit, and is it tracked by batch and expiry?"

Write the answers down as they talk; they go into the BRD afterwards.

**Move on:** "Here's what I build. You'll see it working at the end."

## Slide 4 · What I build (13:00 to 13:30)

**Goal:** 20 seconds of preview. Don't switch to the browser here; the live demo is the last slide.

"This is the app, on sample data. Money at risk comes first, ranked, with one click to act. On the right is the message that lands on your phone every morning. You'll see it working at the end."

If they ask to see it now: "Two more minutes and I'll show you the whole thing live."

## Slide 5 · What moves sales (13:30 to 14:00)

**Goal:** 20 seconds. Link the idea back to something they said; they'll see it in the demo.

"You told me that if your product is at the top of search, it sells. This is that idea, measured. In the sample data, being in the top two results means 46% more sales, and a stockout costs you twice: the days you're out, and about 16% less for the five days after, while your rank climbs back. These numbers are planted in made-up data. On your data, the first job is to measure them. You'll see this working in the demo."

If they lean in, ask: "Where do you see search rank and ad spend by city today? Can it be exported daily?" Otherwise move on.

**Move on:** "Here's how the pieces fit together."

## Slide 6 · How it works (14:00 to 16:00)

**Goal:** ownership, no passwords, numbers from code. One minute.

"Read it left to right. Files come from your five portals. To start, your team uploads them on a web page, the same downloads as today, and I never get a portal password. Next, portals that can email a scheduled report send it by themselves, and a robot handles the rest, one portal at a time, only with your written OK.

Everything inside the green dashed line sits in an AWS account in your name, in Mumbai. Every file is checked first: columns, dates, product codes. A bad file is kept out and named, and the last good one stays. Then plain code does the maths. No AI guesses a number. And for now, money at risk is valued at MRP, until we have your real margins."

**Move on:** "So what does your team actually see every morning? This."

## Slide 7 · What lands every morning (16:00 to 17:00)

**Goal:** show what the team uses from the start, honestly: two pages and an email, not the demo's dashboard.

"Two pages and one email. The Results page is what you'll see in the demo, on your phone: the same ₹2.33 lakh, the same top alerts, each with what to do, and this week's production underneath. The Files page is for whoever does the downloading: drop the five files, and each one says read or rejected, and why. Here Zepto's file was the wrong report. It was kept out and named, someone uploaded the right one, and the numbers were redone by 9:42. The morning email is the first thing you see each day.

The dashboard and the typed questions from the demo come later, on these same numbers, once they're proven on your data."

**Move on:** "And here's everything I can build for you."

## Slide 8 · What I can offer (17:00 to 20:00)

**Goal:** the whole offer, and which part matters most to her. No price and no timeline on this slide.

"This is everything I can build for Lickles. The top row is where we start: one daily view of all five portals with your warehouse and POs, alerts ranked by money at risk, and what to make and when. It runs on the files your team already downloads, so it needs nothing new from you.

The bottom row is where it grows once the top row is proven on your data. No more downloading: portals email their reports, and a robot fetches the rest with your OK. Profit per pack: every ad and discount judged on what each pack actually earns, tested city by city. And the dashboard from the demo, with questions typed in plain words."

**Ask:** "Which of these matters most to you?"

Listen. If growth matters more than ops, start with profit per pack instead of the production suggestion. Don't start with both.

If they ask:
- **"How long does it take?"** "You'd see your own numbers on the results page in the first week."
- **"What does it cost?"** Give the price (see the slide 10 close), then stop talking.
- **"Can you add X?"** "Good idea, that's on the 'where it grows' list." Don't grow the start on the call.

**Move on:** "And this is how I'd work with you."

## Slide 9 · How we'd work together (20:00 to 21:00)

**Goal:** the long game. What working together looks like, not a one-off job. Then hand over to the demo.

"Four things. It's your account: everything runs in AWS in your name, in Mumbai, and if we ever stop working together, it keeps running. It grows in steps: each one adds to the last, nothing is rebuilt, and each is priced once the one before it works. It's looked after: I run and maintain it, reply the same day on working days, and write it all down. And the numbers are honest: every one comes from a calculation on your own files, never an AI guess. Start where it helps most, and grow it as it pays for itself."

If they ask what running it costs: "Roughly ₹10,000 to ₹15,000 a month to run and maintain it, plus about ₹800 a month to AWS, paid by you directly. Anything bigger is quoted on its own." Appendix slide 17 has the AWS breakdown.

**Move on:** "Let me show you it working."

## Slide 10 · Now, let's see it working (21:00 to 30:00)

**Goal:** the demo, the moment the total counts down, and then the close.

"A working demo on made-up data that looks like your products. The portals are mock copies on my laptop. Three things: a robot fetches yesterday's files, you see what needs action, and you see what to make."

**[Do]** Switch to Chrome and run the 4-minute script in Lickles_Demo_Script.pdf. The key moment: stay quiet while ₹3.62 lakh counts down to ₹2.33 lakh, then ask "How would you find this out today, and when?"

If the demo won't start, go back to slide 4: "The screenshot on the left is the app on sample data. The panel on the right is the message that lands on your phone every morning, built from your own files." Read the four lines of the message, then close the same way.

**Close (with the browser still up):** "Can you send me one export from each portal and a copy of the tracker by tomorrow evening? I'll put the first step in writing the same day, and we can start on Tuesday. Who should I send it to?"

**Price, if she hasn't asked yet:** "Starting is ₹20,000, half up front and half once it works on your data: the day's files in under 10 minutes, and the alerts on your results page by 10 am. If it doesn't, you don't pay the second half." Then stop talking and wait. If she pushes back, keep the price and cut the scope: "I can do it for ₹12,000 if we start with two platforms and add the rest after." Never offer it free.

Then: "With it I'll send everything I've assumed about Lickles, 41 points. Tell me where I'm wrong."

**[Do]** Settle the list on page 1 of the call prep before you hang up: the exports date and any NDA, the start date and their days off, the daily contact, who will own the AWS account, and who manages their website's domain.

The start date isn't on any slide; you say it. If the call happens on Monday or later, don't promise Tuesday: say "we start the day after the files arrive".

---

## Appendix · Only when someone asks

Never show these unprompted. In presenter view, type the slide number and press Enter, give the answer, then type the number of the slide you came from. Each answer is about 30 seconds.

**Slide 11 · The list.** You don't need to show it; it's your index. The question decides the slide.

**Slide 12 · "How is it built?"**
"Five stages, left to right. Files come in, every file is checked and stored, code works out the alerts and the production plan, a typed-questions stage comes later, and the results go out every morning. The bold words say when each part arrives: the upload page and the checks are there from day one. Along the bottom: it's your account, logins are encrypted, my access can be removed, and an alert goes out if a run fails."

**Slide 13 · "What if a portal fails?"**
"Each portal runs on its own. Say Zepto's file is wrong one morning: it's kept apart, someone gets an email with the upload link, and the other four go through. The morning message still goes out by 7:50 and says Zepto is missing. It's never shown as zero sales. Once the right file is uploaded, the numbers are redone. That's how mornings run once files come in by themselves. At the start, your team uploads."

**Slide 14 · "What if a file is sent twice, or corrected?"**
"Two checks. The whole file gets a fingerprint, so the same file twice is skipped. A new file is compared row by row: unchanged rows are left alone, a changed row is updated with the old and new value logged, a new row is added, and a row that's missing is kept while someone is asked. You can always see which file changed which number."

**Slide 15 · "Can the AI make up numbers?"**
"No. Code works out every number: the alerts, money at risk, demand, the production suggestion. In the demo there's no AI at all. If typed questions come later, the model only writes the query and the sentence. The numbers come from the query, and code checks every number in the sentence against it. If one doesn't match, the answer isn't shown."

**Slide 16 · "How does one alert reach ₹94,241?"**
"Normal daily sales times the days already out plus the next 14 days, at MRP, if nobody acts. For Peri Peri on Blinkit in Bengaluru that's about ₹5,544 a day times 17 days. ₹16,631 of it is already lost, and ₹77,610 is still at risk from today. MRP overstates the loss, but it ranks the alerts in the right order. With your real margins we'll show what you actually receive."

**Slide 17 · "What does it cost? Is our data safe?"**
"About ₹793 a month to AWS for the fully automated system, before tax, paid by you directly: around ₹20 a morning run, and about ₹200 a month if it sat idle. That's an estimate on assumed file sizes. The account is in your name, in Mumbai, so the data stays in India. My access is a role with two-step login that you can remove in one click, and at the start I never get a portal password."

---

## The 15-minute version

| Min | Slide | What to do |
|---|---|---|
| 0 to 1 | 1 | Opening, then "Did I get anything wrong?" |
| 1 to 5 | 3 | Questions 1, 2 and 4 only |
| 5 to 6 | 7 | "Two pages and one email" |
| 6 to 9 | 8 | The offer: "Which of these matters most to you?" |
| 9 to 14 | 10 | The demo without the optional parts |
| 14 to 15 | browser | The close line and the price |

Skip slides 2, 4, 5, 6 and 9. The other questions go into the BRD you send after the call.

## If something goes wrong

- **The demo won't start:** go back to slide 4 and read the morning message (see the slide 10 section above). Plan B in the demo script has the full message.
- **The screen share fails:** talk through slides 4, 7 and 8 from memory, and offer to send the deck straight after.
- **They want the details now:** "I've written it all up. I'll send it tonight with the first step in writing." Show the BRD only if they ask to see it.
- **Someone technical joins:** go through the appendix in order, 12 to 17.
- **They ask for something not on any slide:** "Good question. Let me check, and I'll answer it in writing tonight." Don't guess.
