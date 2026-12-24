// Speaker notes for the system architecture slide (appendix, slide 12), read by deck.js. Plain text, no em dashes.
module.exports = [
  "Skip this slide unless she, or someone technical, asks how it's built.",
  "This is the full product, not what the two-week pilot delivers. The bold words in each box say when that part arrives.",
  "",
  "60-SECOND WALKTHROUGH",
  "Read it left to right. Each box hands its work to the next.",
  "1. Data ingestion. Every morning at 7 it picks up yesterday's report from each of your five portals, plus your warehouse stock and POs. " +
    "Each portal runs on its own, so if one fails the others still come through. In the pilot your team still downloads the files and uploads them on a web page. " +
    "From month 1 the downloading goes away, one portal at a time.",
  "2. Check and store. Every file is checked for the right columns, dates and product codes. A bad file is set aside and someone gets an email. " +
    "It never gets mixed in. If the same file comes twice, it's counted once. We keep the original files, and the clean data goes into one database.",
  "3. Forecast and decide. This is the part you actually use. Plain code predicts sales for each product, platform and city, and ignores the days you were sold out. " +
    "That gives you the three alerts (out of stock, near expiry, PO at risk) and the production plan: what to make, how much and when. " +
    "We start with a simple weekday average. We only switch to something smarter if it beats that on your own data.",
  "4. Ask. Later, you'll be able to type a question in plain English. The AI looks up the numbers in your database and writes the answer as a sentence. The lookup it used is shown under every answer.",
  "5. Deliver and act. You get a morning message and a simple results page. When your team marks a PO shipped or a slot booked, that goes back in, so the next morning's list is already up to date.",
  "All of it runs in an AWS account in your name, in Mumbai.",
  "",
  "COST",
  "There's no server sitting there running all day. It only runs when there's work, and you only pay for that. Nothing to rent or look after. " +
    "My estimate is about 800 rupees a month before tax (793 in the design note: about 200 if nothing ran, plus about 20 for each morning run). " +
    "That's a guess based on assumed file sizes until we run real files. It covers getting the files in, the database and the maths. " +
    "It doesn't cover the AI questions in box 4 or new forecast models in box 3. And it's the AWS bill, not my fee.",
  "",
  "WHEN EACH PART ARRIVES",
  "Pilot: upload page, checks, database, the three alerts, a weekday-average forecast, the production suggestion for the top 5 SKUs, the morning message and the results page.",
  "Month 1: emailed reports where a portal offers them, then the robot, one portal at a time.",
  "Month 2: a tested forecast and profit per pack.",
  "Month 3: batch size weighed against expiry, and the dashboard if she wants it.",
  "Later: typed questions.",
  "",
  "IF ASKED",
  "What if a portal changes its layout? The check catches it the same morning. That file is set aside, the other portals go through, and you get an email saying which portal and why. " +
    "I only need to fix the part that reads that one portal. Until then someone uploads that file by hand.",
  "What if a login needs an OTP? There are three ways, best first. An authenticator app, so the robot makes the code itself. A shared inbox the system can read. " +
    "Or someone's phone: the system asks 'ready?' and waits up to 30 minutes for the code. If no code comes, that portal goes back to the upload page for the day. We'll test one portal before promising anything.",
  "Who owns the data? You do. The AWS account is in your name. I get access with two-step login, never ownership, and you can take it away. " +
    "Portal logins are stored encrypted. They're never in the code, a sheet, an email or a chat.",
  "What if you stop working on it? You remove my access and it keeps running. Nothing lives on my laptop or in my account. You get a runbook and a handover note with the pilot.",
  "How accurate is the forecast? I won't give you a number until we've measured it on your data. We test it on past weeks: forecast from a past date, then compare with what really sold. " +
    "You'll see how far off it is for your top products from week 2 of the pilot. We only use a smarter model if it beats the simple one in that test.",
  "Can the AI make up numbers? No. Every number comes from a calculation or a database lookup. The AI only turns your question into a lookup and writes the sentence around the answer. " +
    "It never forecasts. The lookup is shown, so anyone can check it.",
  "",
  "DO NOT SAY",
  "Do not say any portal offers an API or an emailed report. Nobody has confirmed it. Say: we ask each portal, and use the first route that works.",
  "The robot runs on a real portal only after her written OK and a check of that portal's terms.",
  "",
  "FOR A TECHNICAL COLLEAGUE",
  "Two triggers start the same pipeline: EventBridge Scheduler at 07:00 IST, and a file landing in S3 (an upload or an emailed report). " +
    "Step Functions runs one branch per portal in parallel, each with its own retries and its own error handling. Lambda does the work. The robot is a container on Lambda. " +
    "The database is Aurora PostgreSQL Serverless v2. It pauses to zero when idle, so the first query after a pause waits about 15 seconds. The 07:00 job does not mind. " +
    "Two alarms, both by email: one if a run fails, one if no run has started by 07:15. CloudTrail records every change to the account's setup.",
  "Forecasting runs on Lambda inside the same morning run. No Amazon Forecast (closed to new customers) and no always-on SageMaker endpoint.",
  "The LLM is not decided. Amazon Bedrock is my preferred option because it stays inside your AWS account and bill. " +
    "On 19 Dec 2026 AWS listed Claude Haiku 5.5 as callable from Mumbai through India cross-Region inference (requests processed in Mumbai or Hyderabad), not single-Region. " +
    "Its listed price is $0.10 per million input tokens and $0.50 per million output tokens on the global profile. Check the India price before quoting.",
  "",
  "The demo you saw runs on my laptop on made-up data. It follows the same steps, but it is not this setup.",
].join("\n");
