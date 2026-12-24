// Builds Lickles_Proposal_Deck.pptx: 10 slides for the call (the live demo at 10), then a 7-slide appendix (11-17)
// for "how is it built?". Slides 6, 7 and 12-17 carry the decisions in docs/adr/ (diagrams redrawn natively). Sample figures come from the
// working demo, after the fetch.
// Run: NODE_PATH=<dir with pptxgenjs> node deck.js <out.pptx> <skill apply_theme.js>
const pptxgen = require("pptxgenjs");
const OUT = process.argv[2];
const { applyTheme } = require(process.argv[3]);

const THEME = {
  name: "Leaf and Chili",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1B1B", lt1: "FFFFFF", dk2: "17352B", lt2: "EEF3EF",
    accent1: "E0482B", accent2: "2F7D5B", accent3: "F2B33D", accent4: "66756E",
    accent5: "CFDDD4", accent6: "8C2F1F", hlink: "2F7D5B", folHlink: "66756E",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Proposal for Lickles";
pres.author = "Sahil Sadhwani";
const C = pres.SchemeColor;

const FOOT = "Proposal for Lickles  |  Dec 2026";
function layout(name, bg, titleColor, footColor) {
  pres.defineSlideMaster({
    title: name,
    background: { color: bg },
    margin: [0.5, 0.5, 0.5, 0.5],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9, h: 0.75, fontSize: 34,
        bold: true, color: titleColor, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: FOOT, options: { x: 0.5, y: 5.2, w: 6, h: 0.25, fontSize: 10, color: footColor, margin: 0 } } },
    ],
    slideNumber: { x: 9.0, y: 5.2, w: 0.5, h: 0.25, fontSize: 10, color: footColor, align: "right" },
  });
}
layout("DARK", THEME.colors.dk2, C.background1, C.accent5);
layout("LIGHT", "FFFFFF", C.text2, C.accent4);

const T = (slide, text, o) => slide.addText(text, { isTextBox: true, margin: 0, fontSize: 14, color: C.text1, ...o });
const box = (slide, o) => slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.08, line: { type: "none" }, ...o });
const arrow = (slide, x, y, w, color) =>
  slide.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color, width: 2, endArrowType: "triangle" } });
// Arrow from (x1, y1) to (x2, y2), with x2 >= x1.
const seg = (slide, x1, y1, x2, y2, color) =>
  slide.addShape(pres.shapes.LINE, { x: x1, y: Math.min(y1, y2), w: x2 - x1, h: Math.abs(y2 - y1), flipV: y2 < y1,
    line: { color, width: 1.5, endArrowType: "triangle" } });
const dot = (slide, x, y, d, fill, label, color) => {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" } });
  if (label) T(slide, label, { x, y, w: d, h: d, align: "center", valign: "middle", bold: true, fontSize: 14, color });
};

// ---------------- 1. What you told me ----------------
pres.addSection({ title: "The problem" });
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "The problem" });
  s.addText("What you told me", { placeholder: "title" });
  const plats = ["Blinkit", "Swiggy Instamart", "Zepto", "Flipkart Minutes", "BB Now"];
  plats.forEach((p, i) => {
    const y = 1.3 + i * 0.56;
    box(s, { x: 0.5, y, w: 2.2, h: 0.44, fill: { color: C.background1 }, objectName: `platform ${p}` });
    T(s, p, { x: 0.6, y, w: 2.0, h: 0.44, valign: "middle", bold: true, color: C.text2 });
    arrow(s, 2.8, y + 0.22, 0.55, C.accent5);
  });
  box(s, { x: 3.5, y: 1.3, w: 2.6, h: 2.68, fill: { color: C.accent1 }, objectName: "manual step" });
  T(s, [
    { text: "Every day, by hand", options: { bold: true, fontSize: 18, breakLine: true } },
    { text: "Download 5 different CSVs. Paste them into the tracker. Fix what broke.", options: { fontSize: 14 } },
  ], { x: 3.7, y: 1.4, w: 2.2, h: 2.48, valign: "middle", color: C.background1, paraSpaceAfter: 8 });
  arrow(s, 6.25, 2.64, 0.6, C.accent5);
  box(s, { x: 7.0, y: 1.9, w: 2.5, h: 1.5, fill: { color: C.background1 }, objectName: "tracker" });
  T(s, [
    { text: "Master tracker", options: { bold: true, fontSize: 18, breakLine: true } },
    { text: "Excel / Google Sheets with your formulas", options: { fontSize: 14 } },
  ], { x: 7.15, y: 1.95, w: 2.2, h: 1.4, valign: "middle", color: C.text2 });
  T(s, "The goal: use sales data to decide what to make, how much, and when.",
    { x: 0.5, y: 4.4, w: 9, h: 0.5, fontSize: 18, italic: true, color: C.accent3 });
  s.addNotes(
    "This is what I took away from our first call. Tell me if I got any of it wrong.\n\n" +
    "Pause and let them correct you. Their correction is free discovery: which platforms are really live, " +
    "who does the downloading, what the tracker looks like.");
}

// ---------------- 2. What the manual process costs ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The problem" });
  s.addText("What the manual process costs", { placeholder: "title" });
  const stats = [
    ["~1 hr", "a day downloading and pasting (my guess: what is yours?)"],
    ["~25 hrs", "a month of someone's time on copy and paste"],
    ["2-3 days", "before a stockout shows up in the tracker"],
  ];
  stats.forEach(([big, small], i) => {
    const x = 0.5 + i * 3.1;
    box(s, { x, y: 1.25, w: 2.8, h: 1.75, fill: { color: C.background2 }, objectName: `stat ${i + 1}` });
    T(s, big, { x: x + 0.2, y: 1.35, w: 2.4, h: 0.8, fontSize: 40, bold: true, color: i === 2 ? C.accent1 : C.text2,
      fontFace: THEME.headFontFace });
    T(s, small, { x: x + 0.2, y: 2.15, w: 2.4, h: 0.75, valign: "top", color: C.text1 });
  });
  // timeline
  s.addShape(pres.shapes.LINE, { x: 1.85, y: 3.6, w: 6.3, h: 0, line: { color: THEME.colors.accent5, width: 3 } });
  const steps = [
    ["Day 1", "Peri Peri makhana sells out on Blinkit, Bengaluru", C.accent1],
    ["Day 2", "Dropped out of search, ads still running", C.accent1],
    ["Day 3", "Someone spots it while updating the tracker", C.text2],
  ];
  steps.forEach(([d, txt, col], i) => {
    const cx = 1.85 + i * 3.15;
    dot(s, cx - 0.15, 3.45, 0.3, col);
    T(s, d, { x: cx - 0.6, y: 3.82, w: 1.2, h: 0.3, bold: true, align: "center", color: col });
    T(s, txt, { x: cx - 1.35, y: 4.12, w: 2.7, h: 0.55, align: "center", fontSize: 12, color: C.text1 });
  });
  T(s, "In the sample data, that one gap costs about ₹16,600 of sales in three days, plus ₹2,400 of ads on an empty shelf.",
    { x: 0.5, y: 4.8, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent4 });
  s.addNotes(
    "The cost is not the hour of pasting. It is the decisions made late.\n\n" +
    "The 1 hour a day is my assumption. Ask 'is that about right?' and replace it with their number out loud.\n" +
    "Then ask: when did you last find out about a stockout or an expired PO too late?");
}

// ---------------- 3. The gap ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The problem" });
  s.addText("The gap nobody fills", { placeholder: "title" });
  const card = (x, head, sub, items, fill, headCol) => {
    box(s, { x, y: 1.25, w: 3.7, h: 2.85, fill: { color: fill }, objectName: head });
    T(s, head, { x: x + 0.25, y: 1.4, w: 3.2, h: 0.4, fontSize: 20, bold: true, color: headCol });
    T(s, sub, { x: x + 0.25, y: 1.8, w: 3.2, h: 0.3, fontSize: 12, italic: true, color: C.accent4 });
    T(s, items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
      { x: x + 0.25, y: 2.2, w: 3.25, h: 1.8, valign: "top", paraSpaceAfter: 6 });
  };
  card(0.5, "Marketplace side", "Analytics tools cover this well",
    ["Shelf and search rank", "Ads and pricing", "Availability by dark store", "Competitor tracking"],
    C.background2, C.text2);
  card(5.8, "Your side", "Lives in your tracker and your factory",
    ["Warehouse stock", "Batches and expiry dates", "POs, dispatch, invoices", "Production: what, how much, when"],
    C.background2, C.accent1);
  dot(s, 4.5, 2.0, 1.0, C.accent1, "", C.background1);
  T(s, "copy\n& paste", { x: 4.5, y: 2.0, w: 1.0, h: 1.0, align: "center", valign: "middle", bold: true,
    fontSize: 13, color: C.background1 });
  T(s, "Today: a person and a spreadsheet", { x: 4.3, y: 3.1, w: 1.4, h: 0.8, align: "center", fontSize: 12,
    color: C.accent4 });
  s.addNotes(
    "Do not attack 1DigitalStack or GobbleCube. Say they are good at the left box.\n\n" +
    "Ask: what do they give you on the right box? If 1DigitalStack already gives you a combined dashboard, " +
    "why is someone still pasting CSVs into the tracker? Listen. The answer decides where we start.");
}

// ---------------- 4. What I build ----------------
pres.addSection({ title: "The solution" });
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The solution" });
  s.addText("What I build", { placeholder: "title" });
  // The demo app's Today screen: money at risk first, ranked, one click to act.
  const SHOT_W = 4.75, SHOT_H = SHOT_W / (1776 / 1014);
  s.addImage({ path: __dirname + "/today.png", x: 0.5, y: 1.2, w: SHOT_W, h: SHOT_H, objectName: "demo app today screen",
    altText: "The demo app's Today screen on sample data: 2.33 lakh rupees at risk in 5 alerts. Top alert: Peri Peri Makhana on Blinkit, Bengaluru, out of stock 3 days with ads still running, with Pause ads and Mark PO shipped buttons." });
  T(s, [
    { text: "The demo app, sample data. ", options: { bold: true, color: C.text2 } },
    { text: "Money at risk first, ranked, one click to act.", options: { color: C.accent4 } },
  ], { x: 0.5, y: 1.2 + SHOT_H + 0.12, w: SHOT_W, h: 0.5, valign: "top", fontSize: 12 });
  box(s, { x: 5.5, y: 1.2, w: 4.0, h: 3.25, fill: { color: C.text2 }, objectName: "morning message" });
  T(s, "Morning message, Sat 19 Dec (sample data)", { x: 5.7, y: 1.3, w: 3.6, h: 0.35, bold: true, fontSize: 13,
    color: C.accent3 });
  const msg = [
    ["OUT OF STOCK 3 days: ", "Peri Peri Makhana, Blinkit, Bengaluru. Hidden from search, ads still running (₹2,400). 1,400 units in warehouse; PO BLK-2291 was due 15 Dec."],
    ["NEAR EXPIRY: ", "Truffle Rice Chips, batch B-0917, 600 units, 24 days of shelf life left."],
    ["PO EXPIRES in 2 days: ", "Instamart, Mumbai, Schezwan Chips, 480 units. Appointment not booked."],
    ["MAKE THIS WEEK: ", "Butter Garlic Makhana, 2 batches, start by 22 Dec. Wasabi Chips: don't, 55 days of stock."],
  ];
  T(s, msg.flatMap(([a, b], i) => [
    { text: a, options: { bold: true, color: C.accent3 } },
    { text: b, options: { color: C.background1, breakLine: i < msg.length - 1 } },
  ]), { x: 5.7, y: 1.72, w: 3.6, h: 2.65, valign: "top", fontSize: 12, paraSpaceAfter: 7 });
  s.addNotes(
    "Twenty seconds. Don't switch to the browser here: the live demo comes at the end, on slide 10.\n\n" +
    "Say: 'This is the app, on sample data: money at risk first, ranked, one click to act. On the right is the message that lands " +
    "on your phone every morning. You'll see it working at the end.'\n\n" +
    "If she asks for the dashboard itself: 'Yes. We start with the same numbers on a plain results page, in an AWS account " +
    "in your name, and on your phone, so we prove them on your data first. The dashboard reads from the same calculations, " +
    "so it is added later without rebuilding anything.'\n\n" +
    "If the demo fails at the end, come back to this slide: the screenshot is the app, and the morning message is what lands on " +
    "your phone at 10 am, built from your own files.");
}


// ---------------- 5. What moves sales ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The solution" });
  s.addText("What moves sales", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{
    name: "Sales index",
    labels: ["#1-2", "#3-4", "#5-7", "#8-10", "#11+"],
    values: [146, 108, 97, 96, 93],
  }], {
    x: 0.5, y: 1.15, w: 5.3, h: 3.55, barDir: "col", objectName: "sales by search position",
    chartColors: [THEME.colors.accent2],
    showTitle: true, title: "Sales by search position (normal day = 100)", titleFontSize: 13,
    titleColor: THEME.colors.dk2, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 13, dataLabelColor: THEME.colors.dk2,
    dataLabelFontFace: "+mn-lt", dataLabelFontBold: true,
    catAxisLabelColor: THEME.colors.accent4, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt",
    valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 170,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 45,
  });
  const stats = [
    ["+46%", "sales when you're in the top 2 search results", C.accent2],
    ["−16%", "for 5 days after a stockout, while rank climbs back", C.accent1],
    ["+₹270", "a day: best move found, ₹500/day of ads on Butter Garlic, Blinkit, Delhi NCR", C.text2],
  ];
  stats.forEach(([big, small, col], i) => {
    const y = 1.2 + i * 1.17;
    box(s, { x: 6.1, y, w: 3.4, h: 1.05, fill: { color: C.background2 }, objectName: `driver stat ${i + 1}` });
    T(s, big, { x: 6.25, y: y + 0.08, w: 3.1, h: 0.45, fontSize: 26, bold: true, color: col,
      fontFace: THEME.headFontFace });
    T(s, small, { x: 6.25, y: y + 0.52, w: 3.1, h: 0.48, fontSize: 11, valign: "top", color: C.text1 });
  });
  T(s, "Made-up sample data. On your data we measure these first, then test one change in one city.",
    { x: 0.5, y: 4.8, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent4 });
  s.addNotes(
    "You said: if your product shows at the top of the search, it sells. This is that idea, measured.\n\n" +
    "On the sample data, being in the top 2 results sells 46% more than a normal day. A stockout costs twice: " +
    "the days you're out, and about 16% lower sales for the five days after while rank recovers.\n\n" +
    "In the demo at the end, this is the Grow sales tab. Its what-if turns this into money: ads or a discount, shown as profit per pack after the platform's " +
    "margin and your cost to make, not just extra units. A 10% discount can sell more packs and still lose money.\n\n" +
    "Be clear the numbers are planted in made-up data. On her data the first job is to measure them, and the honest " +
    "check is a test: change one city for a few weeks, keep a similar city as the control.\n\n" +
    "Ask: where do you see search rank and ad spend by city today, and can it be exported daily? " +
    "What does a pack cost you to make, and what margin does each platform take?");
}

// ---------------- 6. How it works (from ADR index: the whole picture on one page) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The solution" });
  s.addText("How it works", { placeholder: "title" });
  const GREY = THEME.colors.accent4;
  const label = (text, x, y, w, color = C.accent4) =>
    T(s, text, { x, y, w, h: 0.22, fontSize: 9, bold: true, color, charSpacing: 0.5 });

  // Portals
  label("YOUR FIVE PORTALS", 0.5, 1.2, 1.6);
  const plats = ["Blinkit", "Swiggy Instamart", "Zepto", "Flipkart Minutes", "BB Now"];
  plats.forEach((p, i) => {
    const y = 1.5 + i * 0.46;
    box(s, { x: 0.5, y, w: 1.45, h: 0.36, fill: { color: C.background2 }, objectName: `portal ${p}` });
    T(s, p, { x: 0.5, y, w: 1.45, h: 0.36, align: "center", valign: "middle", fontSize: 11, bold: true, color: C.text2 });
  });

  // How files arrive
  label("HOW FILES ARRIVE", 2.35, 1.2, 1.9);
  const routes = [
    ["TO START", "Your team uploads the files on a web page", true],
    ["NEXT", "Portals email a scheduled report", false],
    ["NEXT", "Fetch robot, one portal at a time, with your OK", false],
  ];
  const RY = (i) => 1.5 + i * 0.79;
  routes.forEach(([when, what, now], i) => {
    const y = RY(i);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 2.35, y, w: 1.9, h: 0.66, rectRadius: 0.08,
      fill: { color: now ? C.accent2 : C.background1 },
      line: now ? { type: "none" } : { color: GREY, width: 1, dashType: "dash" }, objectName: `route ${i + 1}` });
    T(s, [
      { text: when, options: { bold: true, fontSize: 9, color: now ? C.accent3 : C.accent1, breakLine: true } },
      { text: what, options: { fontSize: 11, color: now ? C.background1 : C.text2 } },
    ], { x: 2.47, y, w: 1.7, h: 0.66, valign: "middle", lineSpacingMultiple: 0.95 });
    seg(s, 1.97, 2.42, 2.33, y + 0.33, GREY);
  });
  T(s, "Same checks for all three", { x: 2.35, y: 3.9, w: 1.9, h: 0.25, fontSize: 10, italic: true, color: C.accent4 });

  // Everything after arrival sits in the client's AWS account
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.45, y: 1.2, w: 5.05, h: 2.98, rectRadius: 0.1, fill: { color: C.background1 },
    line: { color: THEME.colors.accent2, width: 1.5, dashType: "dash" }, objectName: "client AWS account boundary" });
  label("ALL INSIDE YOUR OWN AWS ACCOUNT, MUMBAI", 4.6, 1.3, 4.5, C.accent2);
  routes.forEach((r, i) => seg(s, 4.27, RY(i) + 0.33, 4.63, 2.42, GREY));

  const node = (x, y, w, h, head, sub, fill, ink, subInk, line) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill },
      line: line || { type: "none" }, objectName: head });
    T(s, [
      { text: head, options: { bold: true, fontSize: 12, color: ink, breakLine: !!sub } },
      ...(sub ? [{ text: sub, options: { fontSize: 9.5, color: subInk } }] : []),
    ], { x: x + 0.08, y, w: w - 0.16, h, align: "center", valign: "middle", lineSpacingMultiple: 0.95 });
  };
  node(4.65, 1.95, 1.4, 0.95, "Check every file", "columns, dates, product codes", C.text2, C.background1, C.accent5);
  node(4.65, 3.25, 1.4, 0.7, "Bad file kept out", "the last good one stays", C.background1, C.accent1, C.text1,
    { color: THEME.colors.accent1, width: 1.25 });
  s.addShape(pres.shapes.LINE, { x: 5.35, y: 2.92, w: 0, h: 0.31, line: { color: THEME.colors.accent1, width: 1.5, dashType: "dash", endArrowType: "triangle" } });

  node(6.4, 1.95, 1.45, 0.95, "Calculations in code", "no AI guess", C.background2, C.text2, C.text1,
    { color: THEME.colors.accent2, width: 1.25 });
  arrow(s, 6.07, 2.42, 0.31, GREY);
  T(s, "ok", { x: 6.07, y: 2.17, w: 0.31, h: 0.2, align: "center", fontSize: 9, bold: true, color: C.accent2 });
  node(6.4, 3.25, 1.45, 0.7, "₹ at MRP for now", "until your real margins", C.background1, C.accent6, C.text1,
    { color: THEME.colors.accent3, width: 1.25 });
  s.addShape(pres.shapes.LINE, { x: 7.12, y: 2.92, w: 0, h: 0.31, flipV: true, line: { color: THEME.colors.accent3, width: 1.5, dashType: "dash", beginArrowType: "triangle" } });

  node(8.2, 1.62, 1.15, 0.62, "Results page", null, C.background1, C.text2, null, { color: THEME.colors.accent2, width: 1.25 });
  node(8.2, 2.6, 1.15, 0.62, "Morning message", null, C.background1, C.text2, null, { color: THEME.colors.accent2, width: 1.25 });
  seg(s, 7.87, 2.42, 8.18, 1.93, GREY);
  seg(s, 7.87, 2.42, 8.18, 2.91, GREY);

  // Three promises
  const ticks = ["No portal passwords to start", "Every number from a calculation", "A file sent twice counts once"];
  ticks.forEach((t, i) => {
    const x = 0.5 + i * 3.05;
    dot(s, x, 4.45, 0.3, C.accent2, "✓", C.background1);
    T(s, t, { x: x + 0.42, y: 4.4, w: 2.55, h: 0.4, valign: "middle", fontSize: 13 });
  });
  s.addNotes(
    "Read it left to right.\n" +
    "1. Files come from your five portals. At the start your team uploads them on a web page, the same downloads as today. " +
    "Next, portals that can email a scheduled report send it, and the fetch robot handles the rest, one portal at a time, only with your written OK.\n" +
    "2. Everything inside the green dashed line sits in an AWS account in your name, in Mumbai, from the first day.\n" +
    "3. Every file is checked: columns, dates, product codes. A bad file is kept out and named; the last good one stays.\n" +
    "4. Plain code does the maths: alerts, money at risk, the production suggestion. No AI guesses a number. " +
    "Money at risk is valued at MRP until we have your real selling prices and margins.\n" +
    "5. Your team sees it on a results page and in a morning message.\n\n" +
    "The dashboard from the demo and typed questions come later. Both read from the same calculations, so they can be added later without rebuilding anything.\n\n" +
    "If someone asks how it's built, the appendix starts at slide 11.");
}

// ---------------- 7. What lands every morning (from ADR-0005: wireframes) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The solution" });
  s.addText("What lands every morning", { placeholder: "title" });
  const PY = 1.15, PH = 3.88, PW = 2.4;
  const phone = (x, name) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: PY, w: PW, h: PH, rectRadius: 0.22, fill: { color: C.background1 },
      line: { color: THEME.colors.accent5, width: 2.5 }, objectName: `${name} wireframe` });
  const t = (text, x, y, w, h, o = {}) => T(s, text, { x, y, w, h, fontSize: 8, valign: "middle", ...o });
  const pill = (x, y, w, h, fill, line) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.05,
    fill: { color: fill }, line: line || { type: "none" } });

  // Results page
  {
    const x = 0.5, ix = x + 0.15, iw = PW - 0.3;
    phone(x, "Results page");
    t("LICKLES · RESULTS", ix, 1.3, iw, 0.17, { bold: true, color: C.accent2 });
    t("Files", ix, 1.3, iw, 0.17, { align: "right", color: C.accent2 });
    t("Sat 19 Dec · as of 09:42", ix, 1.46, iw, 0.16, { color: C.accent4 });
    pill(ix, 1.66, iw, 0.21, C.background2);
    t("✓ 5 of 5 portals in", ix + 0.08, 1.66, iw - 0.1, 0.21, { bold: true, color: C.accent2 });
    t("₹2.33 lakh", ix, 1.9, iw, 0.38, { fontSize: 22, bold: true, color: C.text2, fontFace: THEME.headFontFace });
    t("at risk today, at MRP · 5 alerts", ix, 2.27, iw, 0.17, { color: C.accent4 });
    const alerts = [
      ["OUT OF STOCK", "₹94,241", "Peri Peri Popped Lotus Seeds", "Blinkit · Bengaluru → Pause ads, dispatch BLK-2291", C.accent1],
      ["NEAR EXPIRY", "₹59,400", "Brown Rice Chips, Truffle", "Warehouse · B-0917 → Push to fastest platform", C.accent6],
      ["PO AT RISK", "₹47,520", "Brown Rice Chips, Schezwan", "Instamart · Mumbai → Book the slot today", C.accent6],
    ];
    alerts.forEach(([type, rs, prod, act, col], i) => {
      const y = 2.5 + i * 0.56;
      pill(ix, y, iw, 0.5, C.background1, { color: THEME.colors.accent5, width: 0.75 });
      t(type, ix + 0.07, y + 0.03, 1.2, 0.15, { bold: true, fontSize: 7.5, color: col });
      t(rs, ix + 0.07, y + 0.03, iw - 0.14, 0.15, { bold: true, align: "right", color: C.text1 });
      t(prod, ix + 0.07, y + 0.18, iw - 0.14, 0.15, { bold: true, color: C.text1 });
      t(act, ix + 0.07, y + 0.33, iw - 0.1, 0.15, { fontSize: 7, color: C.accent2 });
    });
    t("THIS WEEK'S PRODUCTION", ix, 4.2, iw, 0.15, { bold: true, fontSize: 7.5, color: C.accent2 });
    [["Peri Peri: 2 batches", "start by 24 Dec"], ["Butter Garlic: 2 batches", "start by 22 Dec"]].forEach(([a, b], i) => {
      t(a, ix, 4.36 + i * 0.16, iw, 0.16, { bold: true, color: C.text1 });
      t(b, ix, 4.36 + i * 0.16, iw, 0.16, { align: "right", color: C.accent4 });
    });
    pill(ix, 4.73, iw, 0.2, C.background2);
    t("Combined daily view · Excel ↓", ix, 4.73, iw, 0.2, { bold: true, align: "center", color: C.accent2 });
  }

  // Files page
  {
    const x = 3.1, ix = x + 0.15, iw = PW - 0.3;
    phone(x, "Files page");
    t("LICKLES · FILES", ix, 1.3, iw, 0.17, { bold: true, color: C.accent2 });
    t("Results", ix, 1.3, iw, 0.17, { align: "right", color: C.accent2 });
    t("Sat 19 Dec · 09:15", ix, 1.46, iw, 0.16, { color: C.accent4 });
    pill(ix, 1.68, iw, 0.5, C.background1, { color: THEME.colors.accent2, width: 1, dashType: "dash" });
    t([{ text: "Drop today's files here", options: { bold: true, fontSize: 8.5, color: C.text2, breakLine: true } },
       { text: "or choose files · day: 18 Dec", options: { fontSize: 7.5, color: C.accent4 } }],
      ix, 1.68, iw, 0.5, { align: "center" });
    t("TODAY'S FILES", ix, 2.27, iw, 0.15, { bold: true, fontSize: 7.5, color: C.accent2 });
    const files = [
      ["Blinkit", "✓ Read · uploaded 09:12", "ok"],
      ["Swiggy Instamart", "✓ Read · uploaded 09:12", "ok"],
      ["Zepto", "✕ Rejected: no \"Closing stock\" column", "bad"],
      ["Flipkart Minutes", "✓ Read, see notes", "ok"],
      ["BB Now", "Waiting for the file", "wait"],
    ];
    files.forEach(([p, st, kind], i) => {
      const y = 2.45 + i * 0.41;
      const line = kind === "bad" ? { color: THEME.colors.accent1, width: 1 } : kind === "wait" ? { color: THEME.colors.accent3, width: 1 }
        : { color: THEME.colors.accent5, width: 0.75 };
      pill(ix, y, iw, 0.36, C.background1, line);
      t(p, ix + 0.07, y + 0.03, iw - 0.14, 0.15, { bold: true, color: C.text1 });
      t(st, ix + 0.07, y + 0.18, iw - 0.1, 0.15, { fontSize: 7.5, bold: kind === "bad",
        color: kind === "bad" ? C.accent1 : kind === "wait" ? C.accent6 : C.accent2 });
    });
    t("RUN HISTORY", ix, 4.53, iw, 0.15, { bold: true, fontSize: 7.5, color: C.accent2 });
    t("Fri 18 Dec · 5 of 5 read · email 09:51", ix, 4.69, iw, 0.15, { fontSize: 7.5, color: C.text1 });
    t("Thu 17 Dec · 5 of 5 read · Zepto resent", ix, 4.84, iw, 0.15, { fontSize: 7.5, color: C.text1 });
  }

  // What each one is for
  T(s, "Two pages and one email", { x: 5.85, y: 1.15, w: 3.65, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  const rows = [
    ["Results page", "Everyone; the founder mostly on a phone. What needs action today, ranked by ₹, and what to make this week."],
    ["Files page", "The ops person, on a laptop. Drop the five files; each says read or rejected, and why. Here Zepto was fixed by 09:42."],
    ["Morning email, by 10 am", "₹ at risk, the top 3 alerts, sold yesterday, any missing file. One link to the Results page."],
  ];
  rows.forEach(([h, b], i) => {
    const y = 1.68 + i * 0.85;
    dot(s, 5.85, y + 0.02, 0.34, C.accent2, String(i + 1), C.background1);
    T(s, [
      { text: h, options: { bold: true, fontSize: 13, color: C.text2, breakLine: true } },
      { text: b, options: { fontSize: 11, color: C.text1 } },
    ], { x: 6.32, y, w: 3.18, h: 0.8, valign: "top" });
  });
  box(s, { x: 5.85, y: 4.27, w: 3.65, h: 0.55, fill: { color: C.background2 }, objectName: "later" });
  T(s, [
    { text: "Later, on the same numbers: ", options: { bold: true, color: C.accent1 } },
    { text: "the dashboard and typed questions from the demo.", options: { color: C.text1 } },
  ], { x: 5.97, y: 4.27, w: 3.45, h: 0.55, valign: "middle", fontSize: 11 });
  T(s, "Sketches on the demo's sample data. File states are examples.", { x: 5.85, y: 4.88, w: 3.65, h: 0.2, fontSize: 9, italic: true, color: C.accent4 });
  s.addNotes(
    "Thirty seconds. This is what your team uses every morning from the start: two pages and one email. The demo's dashboard comes later, on the same numbers.\n\n" +
    "Results page: the same ₹2.33 lakh and the same top alerts they will see in the demo at the end, on a phone, with what to do about each. " +
    "This week's production sits under it, and the combined daily view downloads as Excel for your tracker.\n\n" +
    "Files page: your team drops the five files at once. Each one says read or rejected, and why. Here Zepto's file was the wrong report, " +
    "so it was kept out and named; they downloaded the right one and the numbers were redone by 09:42. The other four never waited.\n\n" +
    "Morning email: the first screen of the day, without opening anything.\n\n" +
    "Then slide 8: everything I can build, of which this is the start.");
}

// ---------------- 8. What I can offer ----------------
pres.addSection({ title: "What I offer" });
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "What I offer" });
  s.addText("What I can offer", { placeholder: "title" });
  // Top row: where we start, on the files the team already downloads. Bottom row: where it grows.
  const label = (text, y) => T(s, text, { x: 0.5, y, w: 9, h: 0.22, fontSize: 10, bold: true, color: C.accent2, charSpacing: 0.5 });
  label("WHERE WE START", 1.1);
  label("WHERE IT GROWS", 2.92);
  const offers = [
    ["One daily view", "All five portals, your warehouse stock and POs in one table, every morning."],
    ["Alerts ranked by ₹", "Out of stock, near expiry and PO at risk, each with what to do."],
    ["What to make, and when", "A weekly production suggestion. Later, batch sizes weighed against expiry."],
    ["No more downloading", "Portals email scheduled reports; a robot fetches the rest, with your OK."],
    ["Profit per pack", "Ads and discounts judged on what each pack earns, tested city by city."],
    ["Ask and explore", "The dashboard from the demo, and questions typed in plain words."],
  ];
  offers.forEach(([h, b], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.5 + col * 3.07, y = row === 0 ? 1.38 : 3.2;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 2.86, h: 1.5, rectRadius: 0.08,
      fill: { color: row === 0 ? C.background2 : C.background1 },
      line: row === 0 ? { type: "none" } : { color: THEME.colors.accent4, width: 1, dashType: "dash" }, objectName: `offer ${h}` });
    T(s, h, { x: x + 0.2, y: y + 0.15, w: 2.5, h: 0.4, valign: "middle", fontSize: 16, bold: true,
      color: row === 0 ? C.text2 : C.accent1 });
    T(s, b, { x: x + 0.2, y: y + 0.6, w: 2.5, h: 0.8, valign: "top", fontSize: 13, color: C.text1 });
  });
  s.addNotes(
    "This is the whole offer, not a list to buy at once. Don't read the cards.\n\n" +
    "Say: 'The top row is where we start. It runs on the files your team already downloads, so it needs nothing new from you. " +
    "The bottom row is where it goes once the top row is proven on your data: no more downloading, profit per pack, and the dashboard.'\n\n" +
    "Ask: 'Which of these matters most to you?' Listen. If growth matters more than ops, start with profit per pack instead of " +
    "the production suggestion. Don't start with both.\n\n" +
    "No price and no timeline here. If she asks how long: 'You'd see your own numbers on the results page within the first week.'");
}

// ---------------- 9. How we'd work together ----------------
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "What I offer" });
  s.addText("How we'd work together", { placeholder: "title" });
  const terms = [
    ["Your account", "It runs in an AWS account in your name, in Mumbai. Your data stays in India."],
    ["Grows in steps", "Each step adds to the last. Nothing is rebuilt, and each is priced once the one before works."],
    ["Looked after", "I run and maintain it, reply the same day on working days, and write it all down."],
    ["Honest numbers", "Every number comes from a calculation on your own files. No AI guesses."],
  ];
  terms.forEach(([h, b], i) => {
    const x = 0.5 + i * 2.3;
    box(s, { x, y: 1.3, w: 2.1, h: 1.95, fill: { color: i === 0 ? C.accent1 : C.background1 }, objectName: h });
    T(s, h, { x: x + 0.15, y: 1.45, w: 1.8, h: 0.4, valign: "top", bold: true, fontSize: 17,
      color: i === 0 ? C.background1 : C.text2 });
    T(s, b, { x: x + 0.15, y: 1.95, w: 1.8, h: 1.2, valign: "top", fontSize: 13, color: i === 0 ? C.background1 : C.text1 });
  });
  T(s, "Start where it helps most. Grow it as it pays for itself.",
    { x: 0.5, y: 3.65, w: 9, h: 0.4, fontSize: 18, italic: true, color: C.accent3, objectName: "long game" });
  s.addNotes(
    "This is the long game: what working together looks like, not a one-off job.\n\n" +
    "Say the four cards in a line each. Ownership first: if we ever stop working together, it keeps running in her account.\n\n" +
    "Price only if she asks here; otherwise it comes with the close after the demo (slide 10's notes). Don't price the later steps. " +
    "If she asks what running it costs: roughly ₹10,000 to ₹15,000 a month to run and maintain, plus the AWS bill of about ₹800 " +
    "a month, paid by her directly (slide 17).\n\n" +
    "Then: 'Let me show you it working.'");
}

// ---------------- 10. Now, let's see it working (the live demo) ----------------
pres.addSection({ title: "The demo" });
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "The demo" });
  s.addText("Now, let's see it working", { placeholder: "title" });
  T(s, "A working demo on made-up data that looks like your products. The portals are mock copies on my laptop.",
    { x: 0.5, y: 1.1, w: 9, h: 0.4, fontSize: 15, color: C.accent5 });
  const beats = [
    ["Fetch yesterday's files", "A robot logs into five mock portals, downloads each report and checks it."],
    ["See what needs action", "Money at risk counts down as yesterday's restocks close the alerts."],
    ["Decide what to make", "The production plan, and what grows sales at your margins."],
  ];
  beats.forEach(([h, b], i) => {
    const x = 0.5 + i * 3.07;
    box(s, { x, y: 1.8, w: 2.86, h: 2.05, fill: { color: C.background1 }, objectName: `demo step ${i + 1}` });
    dot(s, x + 0.2, 1.98, 0.46, C.accent1, String(i + 1), C.background1);
    T(s, h, { x: x + 0.2, y: 2.58, w: 2.5, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
    T(s, b, { x: x + 0.2, y: 3.0, w: 2.5, h: 0.75, valign: "top", fontSize: 13, color: C.text1 });
  });
  T(s, "About 4 minutes. Every number on screen is sample data.",
    { x: 0.5, y: 4.2, w: 9, h: 0.4, fontSize: 16, italic: true, color: C.accent3 });
  s.addNotes(
    "Say: 'Let me show you it working.' Then switch to the browser (http://localhost:8600, Today tab) " +
    "and run the 4-minute script in Lickles_Demo_Script.pdf.\n\n" +
    "The beat to land: Today starts at 3.62 lakh rupees at risk in 18 alerts, on data up to the 17th. Fetch yesterday's files, " +
    "click See today, and stay quiet while the total counts down to 2.33 lakh in 5 alerts. Yesterday's files show 14 shelves " +
    "were restocked, so those alerts closed by themselves; what's left still needs a person.\n\n" +
    "Close after the demo, while the browser is still up: 'Can you send me one export from each portal and a copy of the tracker " +
    "by tomorrow evening? I'll put the first step in writing the same day, and we can start on Tuesday. Who should I send it to?' " +
    "If she asks the price: 'Starting is ₹20,000, half up front and half once it works on your data: the day's files in under " +
    "10 minutes, and the alerts on your results page by 10 am. If it doesn't, you don't pay the second half.' Then stop talking. " +
    "If she pushes back, keep the price and start with two platforms for ₹12,000. Never free.\n\n" +
    "Then: 'With it I'll send everything I've assumed about Lickles, 41 points. Tell me where I'm wrong.'\n\n" +
    "If the demo fails: go back to slide 4. The screenshot is the app, and the morning message is what lands on your phone every morning, " +
    "built from your own files. Then close the same way.");
}

// ---------------- 11. Appendix contents ----------------
pres.addSection({ title: "Appendix: how it's built" });
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Appendix: how it's built" });
  s.addText("Appendix: how it's built", { placeholder: "title" });
  T(s, "Backup slides from our design decisions. Show one only when someone asks.",
    { x: 0.5, y: 1.1, w: 9, h: 0.35, fontSize: 14, color: C.accent5 });
  const rows = [
    ["How is it built?", "System architecture"],
    ["What if a portal fails?", "When one portal fails"],
    ["What if a file is sent twice, or corrected?", "Nothing is counted twice"],
    ["Can the AI make up numbers?", "Every number comes from a calculation"],
    ["How does one alert reach ₹94,241?", "₹ at risk is valued at MRP for now"],
    ["What does it cost? Is our data safe?", "What it costs, and who can touch it"],
  ];
  rows.forEach(([q, a], i) => {
    const y = 1.65 + i * 0.52;
    dot(s, 0.5, y + 0.02, 0.38, C.accent1, String(12 + i), C.background1);
    T(s, q, { x: 1.05, y, w: 4.4, h: 0.42, valign: "middle", fontSize: 16, bold: true, color: C.background1 });
    T(s, a, { x: 5.55, y, w: 3.95, h: 0.42, valign: "middle", fontSize: 13, color: C.accent5 });
  });
  s.addNotes(
    "Nothing after slide 10 is part of the pitch. These are answers to have ready.\n\n" +
    "In presenter view, type the slide number and press Enter to jump straight to it, then go back to where you were. " +
    "If nobody asks how it's built, never show these.");
}

// ---------------- 12. System architecture (appendix) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "Appendix: how it's built" });
  // Five stages, left to right, on a security and operations band. Bold tags say when each part arrives.
  // Icons: official AWS Architecture Icons (release 31 Jul 2026), unaltered, in aws-icons/.
  const ICON = (n) => `${__dirname}/aws-icons/${n}.png`;
  // Local helpers: 10 pt text, small-radius boxes, grey connector lines.
  const txt = (text, o) => s.addText(text, { isTextBox: true, margin: 0, fontSize: 10, color: C.text1, ...o });
  const rbox = (o) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { rectRadius: 0.06, line: { type: "none" }, ...o });
  const GREY = THEME.colors.accent4;
  const ln = (o, l) => s.addShape(pres.shapes.LINE, { w: 0, h: 0, ...o, line: { color: GREY, width: 1.5, ...l } });

  s.addText("System architecture", { placeholder: "title" });

  // ---- Cost callout, top right ----
  rbox({ x: 5.3, y: 0.27, w: 4.2, h: 0.8, fill: { color: C.background2 }, objectName: "cost callout" });
  txt([
    { text: "No server running all day. You pay only when it runs.", options: { bold: true, fontSize: 11, color: C.text2, breakLine: true } },
    { text: "Our estimate: about ₹800 a month to AWS before tax, on guessed file sizes. It covers getting the files in, " +
        "storing them and the maths. Not the AI questions or new forecast models.", options: {} },
  ], { x: 5.4, y: 0.27, w: 4.0, h: 0.8, valign: "middle", lineSpacingMultiple: 0.92, objectName: "cost text" });

  // ---- Five stages ----
  const X0 = 0.5, GAP = 0.075;
  const HDR_Y = 1.17, HDR_H = 0.44, CARD_Y = 1.65, CARD_H = 2.73;     // cards end at 4.38
  const LANE_Y = 4.52, BAND_Y = 4.64, BAND_H = 0.44;                   // band ends at 5.08
  const ICO = 0.36;

  // when: bold tag in front of a line. On the dark card it is amber, elsewhere dark chili.
  const stages = [
    {
      name: "Data ingestion", outcome: "Files come in by themselves", w: 2.4, head: C.accent2,
      icons: [["eventbridge", "EventBridge\nScheduler", 0.76], ["s3", "Amazon\nS3", 0.5], ["stepfunctions", "Step\nFunctions", 0.6], ["lambda", "AWS\nLambda", 0.5]],
      body: [
        [null, "Your 5 portals, plus warehouse stock and POs. Runs at 7 am."],
        [null, "One portal failing never stops the rest."],
        ["To start:", "your team uploads."],
        ["Next:", "files arrive by themselves."],
      ],
    },
    {
      name: "Check and store", outcome: "Bad files kept out", w: 1.55, head: C.accent2,
      icons: [["s3", "Amazon\nS3", 0.6], ["aurora", "Amazon\nAurora", 0.6]],
      body: [
        [null, "Checks columns, dates, codes."],
        [null, "Bad files kept out. Repeats count once."],
        ["To start:", "from day one."],
      ],
    },
    {
      name: "Forecast and decide", outcome: "Alerts and a production plan", w: 1.9, head: C.accent1, dark: true,
      icons: [["lambda", "AWS\nLambda", 0.6], ["aurora", "Amazon\nAurora", 0.6]],
      body: [
        [null, "Forecast per product, platform, city."],
        [null, "Three alerts, and what to make when."],
        ["To start:", "weekday average."],
        ["Then:", "smarter model, if better."],
      ],
    },
    {
      name: "Ask", outcome: "Type a question", w: 1.45, head: C.accent4, later: true,
      icons: [["bedrock", "Amazon\nBedrock", 0.6], ["aurora", "Amazon\nAurora", 0.6]],
      body: [
        [null, "Ask in plain words, get a sentence back."],
        [null, "Numbers only from your data."],
        ["Later.", ""],
      ],
    },
    {
      name: "Deliver and act", outcome: "Sent every morning", w: 1.4, head: C.accent2,
      icons: [["ses", "Amazon\nSES", 0.52], ["cloudfront", "Amazon\nCloudFront", 0.74]],
      body: [
        ["To start:", "morning message and results page."],
        ["Later:", "dashboard, if wanted."],
      ],
    },
  ];

  let x = X0;
  stages.forEach((st, i) => {
    st.x = x; st.mid = x + st.w / 2;
    const ink = st.dark ? C.background1 : C.text1;
    const tag = st.dark ? C.accent3 : C.accent6;

    // header: number, name, one-line outcome
    rbox({ x, y: HDR_Y, w: st.w, h: HDR_H, fill: { color: st.head }, objectName: `stage ${i + 1} header` });
    txt([
      { text: `${i + 1}  ${st.name}`, options: { bold: true, fontSize: 12, color: C.background1, breakLine: true } },
      { text: st.outcome, options: { fontSize: 10, color: C.background1 } },
    ], { x: x + 0.1, y: HDR_Y, w: st.w - 0.13, h: HDR_H, valign: "middle", lineSpacingMultiple: 0.95, objectName: `stage ${i + 1} title` });

    // card
    if (st.later) {
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: CARD_Y, w: st.w, h: CARD_H, rectRadius: 0.06, fill: { color: C.background1 },
        line: { color: GREY, width: 1.25, dashType: "dash" }, objectName: `stage ${i + 1} card (later)` });
    } else {
      rbox({ x, y: CARD_Y, w: st.w, h: CARD_H, fill: { color: st.dark ? C.text2 : C.background2 }, objectName: `stage ${i + 1} card` });
    }

    // AWS icons with their names
    const inner = st.w - 0.1;
    const cells = st.icons.map((ic) => ic[2] || inner / st.icons.length);
    let cx = x + 0.05 + (inner - cells.reduce((a, b) => a + b, 0)) / 2;
    st.icons.forEach(([file, label], k) => {
      s.addImage({ path: ICON(file), x: cx + (cells[k] - ICO) / 2, y: CARD_Y + 0.1, w: ICO, h: ICO, altText: `AWS icon: ${label.replace("\n", " ")}`, objectName: `icon ${label.replace("\n", " ")}` });
      txt(label, { x: cx, y: CARD_Y + 0.1 + ICO + 0.03, w: cells[k], h: 0.32, align: "center", valign: "top", color: ink,
        lineSpacingMultiple: 0.9, objectName: `label ${label.replace("\n", " ")}` });
      cx += cells[k];
    });

    // text
    const runs = [];
    st.body.forEach(([when, text], k) => {
      const last = k === st.body.length - 1;
      if (when) runs.push({ text: when + (text ? " " : ""), options: { bold: true, color: tag, breakLine: !text && !last } });
      if (text) runs.push({ text, options: { color: ink, breakLine: !last } });
    });
    const ty = CARD_Y + 0.1 + ICO + 0.03 + 0.32 + 0.03;
    txt(runs, { x: x + 0.1, y: ty, w: st.w - 0.2, h: CARD_Y + CARD_H - 0.05 - ty, valign: "top", fontSize: 11,
      lineSpacingMultiple: 0.95, paraSpaceAfter: 6, objectName: `stage ${i + 1} text` });

    x += st.w + GAP;
  });

  // flow markers between the stage headers
  stages.slice(0, -1).forEach((st, i) => {
    const cx = st.x + st.w + GAP / 2, cy = HDR_Y + HDR_H / 2;
    s.addShape(pres.shapes.OVAL, { x: cx - 0.11, y: cy - 0.11, w: 0.22, h: 0.22, fill: { color: C.background1 },
      line: { color: C.text2, width: 1 }, objectName: `flow ${i + 1} to ${i + 2}` });
    s.addShape("triangle", { x: cx - 0.045, y: cy - 0.055, w: 0.11, h: 0.11, rotate: 90, fill: { color: C.text2 },
      line: { type: "none" }, objectName: `flow arrow ${i + 1}` });
  });

  // feedback loop: stage 5 back into stage 2
  const bottom = CARD_Y + CARD_H;
  ln({ x: stages[4].mid, y: bottom + 0.01, h: LANE_Y - bottom - 0.01 });
  ln({ x: stages[1].mid, y: LANE_Y, w: stages[4].mid - stages[1].mid });
  ln({ x: stages[1].mid, y: bottom + 0.02, h: LANE_Y - bottom - 0.02 }, { beginArrowType: "triangle" });
  const loopText = "Your team's updates go into the next morning's run";
  const loopMid = (stages[1].mid + stages[4].mid) / 2;
  txt(loopText, { x: loopMid - 1.6, y: LANE_Y - 0.1, w: 3.2, h: 0.2, align: "center", valign: "middle", fill: { color: C.background1 },
    objectName: "feedback loop label" });

  // ---- Security and operations band ----
  rbox({ x: X0, y: BAND_Y, w: 9, h: BAND_H, fill: { color: C.accent5 }, objectName: "security and operations band" });
  txt("Security and upkeep", { x: 0.62, y: BAND_Y, w: 0.95, h: BAND_H, valign: "middle", bold: true, color: C.text2,
    lineSpacingMultiple: 0.92, objectName: "band label" });
  const band = [
    [null, "Your AWS account", "Mumbai region", 1.2],
    ["ssm", "Logins encrypted", "Parameter Store", 1.5],
    ["iam", "Access you can remove", "IAM role", 1.85],
    ["cloudwatch", "Alerts if a run fails", "Amazon CloudWatch", 1.68],
    ["cloudtrail", "Audit trail", "AWS CloudTrail", 1.35],
  ];
  let bx = 1.75;
  band.forEach(([file, head, sub, w]) => {
    let tx = bx;
    if (file) {
      s.addImage({ path: ICON(file), x: bx, y: BAND_Y + (BAND_H - 0.3) / 2, w: 0.3, h: 0.3, altText: `AWS icon: ${sub}`, objectName: `icon ${sub}` });
      tx = bx + 0.36;
    }
    txt([
      { text: head, options: { bold: true, color: C.text2, breakLine: true } },
      { text: sub, options: { color: C.text1 } },
    ], { x: tx, y: BAND_Y, w: bx + w - tx - 0.05, h: BAND_H, valign: "middle", lineSpacingMultiple: 0.92, objectName: `band: ${head}` });
    bx += w;
  });

  s.addNotes(require(__dirname + "/architecture_notes.js"));
}


// ---------------- 13. When one portal fails (ADR-0003) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "Appendix: how it's built" });
  s.addText("When one portal fails", { placeholder: "title" });
  T(s, "Once files arrive by themselves, each portal runs on its own every morning at 7. Zepto is only an example.",
    { x: 0.5, y: 1.08, w: 9, h: 0.3, fontSize: 12, color: C.accent4 });
  const lanes = [
    ["Blinkit", true], ["Swiggy Instamart", true], ["Zepto", false], ["Flipkart Minutes", true], ["BB Now", true],
  ];
  lanes.forEach(([p, ok], i) => {
    const y = 1.48 + i * 0.36;
    box(s, { x: 0.5, y, w: 1.55, h: 0.3, fill: { color: C.background2 }, objectName: `lane ${p}` });
    T(s, p, { x: 0.6, y, w: 1.45, h: 0.3, valign: "middle", fontSize: 11, bold: true, color: C.text2 });
    T(s, ok ? "✓  File in, checked, saved" : "✕  Check failed: kept apart. Email with the upload link",
      { x: 2.2, y, w: 4.2, h: 0.3, valign: "middle", fontSize: 11, bold: !ok, color: ok ? C.accent2 : C.accent1 });
  });
  box(s, { x: 6.5, y: 1.48, w: 3.0, h: 1.74, fill: { color: C.text2 }, objectName: "morning message goes out" });
  T(s, [
    { text: "The message still goes out", options: { bold: true, fontSize: 14, color: C.background1, breakLine: true } },
    { text: "Calculations run on whatever arrived. Zepto's alerts are paused and labelled \"missing today\". " +
        "A missing file is never shown as zero sales.", options: { fontSize: 11, color: C.accent5 } },
  ], { x: 6.68, y: 1.48, w: 2.7, h: 1.74, valign: "middle", paraSpaceAfter: 4 });

  // the morning, minute by minute
  const steps = [
    ["07:00", "Run starts, five branches at once"],
    ["about 07:15", "Good files are in, checked and saved"],
    ["about 07:30", "Tries run out; failure email with the upload link"],
    ["07:50 latest", "Message goes out, never held back"],
    ["10:00", "Still missing? Reminder to ops and the owner"],
    ["Any time after", "File uploaded, numbers redone, short update"],
  ];
  const X0 = 1.25, STEP = 1.5;
  s.addShape(pres.shapes.LINE, { x: X0, y: 3.62, w: STEP * 5, h: 0, line: { color: THEME.colors.accent5, width: 3 } });
  steps.forEach(([tm, txt], i) => {
    const cx = X0 + i * STEP;
    const col = i === 2 || i === 4 ? C.accent1 : C.accent2;
    dot(s, cx - 0.13, 3.49, 0.26, col);
    T(s, tm, { x: cx - 0.72, y: 3.82, w: 1.44, h: 0.25, align: "center", bold: true, fontSize: 12, color: col });
    T(s, txt, { x: cx - 0.72, y: 4.07, w: 1.44, h: 0.62, align: "center", valign: "top", fontSize: 10.5, color: C.text1 });
  });
  T(s, "Times after 07:00 are design targets, not measurements. At the start your team uploads the files; this is how mornings run once files come in by themselves.",
    { x: 0.5, y: 4.78, w: 9, h: 0.32, fontSize: 10, italic: true, color: C.accent4 });
  s.addNotes(
    "Each portal runs on its own branch, with its own retries: 1, 5, then 15 minutes. One failure never holds up the rest.\n\n" +
    "A bad or missing file gets a failure email straight away: which portal, why, and the upload link. The morning message goes out by 07:50 whatever happens, " +
    "and says what is missing. Once someone uploads the file, the numbers are redone and a short update goes out.\n\n" +
    "Route per portal, first one that works: an API or SFTP feed, then an emailed report, then the robot once you've given written OK for that portal. " +
    "The upload page always works. Nobody has confirmed an API or emailed report for any portal yet, so none is assumed.");
}

// ---------------- 14. Nothing is counted twice (ADR-0003, the hash rule) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "Appendix: how it's built" });
  s.addText("Nothing is counted twice", { placeholder: "title" });
  // Step 1: the whole file
  T(s, "STEP 1 · THE WHOLE FILE", { x: 0.5, y: 1.15, w: 3, h: 0.25, fontSize: 10, bold: true, color: C.accent2 });
  const flow = [
    ["A file arrives", "schedule, email or upload", C.background2, C.text2],
    ["Fingerprint the whole file", "same file, same fingerprint", C.text2, C.background1],
    ["Seen before? Skip it", "nothing changes; the repeat is logged", C.background2, C.text2],
  ];
  flow.forEach(([h, sub, fill, ink], i) => {
    const y = 1.48 + i * 0.95;
    box(s, { x: 0.5, y, w: 2.9, h: 0.72, fill: { color: fill }, objectName: h });
    T(s, [
      { text: h, options: { bold: true, fontSize: 13, color: ink, breakLine: true } },
      { text: sub, options: { fontSize: 10.5, color: ink === C.background1 ? C.accent5 : C.text1 } },
    ], { x: 0.65, y, w: 2.6, h: 0.72, valign: "middle" });
    if (i < 2) s.addShape(pres.shapes.LINE, { x: 1.95, y: y + 0.74, w: 0, h: 0.19, line: { color: THEME.colors.accent4, width: 1.5, endArrowType: "triangle" } });
  });
  T(s, "New file? Compare it row by row →", { x: 0.5, y: 4.4, w: 2.9, h: 0.3, fontSize: 11, bold: true, color: C.accent1 });

  // Step 2: each row
  T(s, "STEP 2 · EACH ROW   key: day + product + platform + city", { x: 3.8, y: 1.15, w: 5.7, h: 0.25, fontSize: 10, bold: true, color: C.accent2 });
  const hdr = (t) => ({ text: t, options: { bold: true, color: THEME.colors.lt1, fill: { color: THEME.colors.dk2 } } });
  const rows = [
    ["18 Dec · Peri Peri · Mumbai", "40 sold", "40 sold", "Same: left alone"],
    ["18 Dec · Peri Peri · Hyderabad", "52 sold", "58 sold", "Updated, logged 52 → 58"],
    ["18 Dec · Butter Garlic · Hyderabad", "none", "17 sold", "Added, logged"],
    ["18 Dec · Wasabi · Mumbai", "9 sold", "not in file", "Kept; a person is asked"],
  ];
  s.addTable([[hdr("Row (Zepto)"), hdr("Saved"), hdr("Re-sent"), hdr("What happens")],
    ...rows.map((r) => r.map((c, j) => ({ text: c, options: { bold: j === 3, color: j === 3 ? THEME.colors.accent2 : THEME.colors.dk1 } })))], {
    x: 3.8, y: 1.48, w: 5.7, colW: [2.2, 0.8, 0.9, 1.8], fontSize: 10.5, fontFace: "+mn-lt", rowH: 0.42, valign: "middle",
    border: { type: "solid", pt: 0.75, color: THEME.colors.accent5 }, fill: { color: THEME.colors.lt1 }, margin: 0.06,
    objectName: "row comparison",
  });
  box(s, { x: 3.8, y: 3.75, w: 5.7, h: 0.6, fill: { color: C.background2 }, objectName: "change log" });
  T(s, [
    { text: "Change log: ", options: { bold: true, color: C.text2 } },
    { text: "which row, old value, new value, which file, who or what sent it, and when.", options: { color: C.text1 } },
  ], { x: 3.95, y: 3.75, w: 5.45, h: 0.6, valign: "middle", fontSize: 12 });
  T(s, "Sample rows; products and numbers are made up. A wrong correction can be undone: the upload page can bring an earlier file back.",
    { x: 3.8, y: 4.45, w: 5.7, h: 0.45, fontSize: 10, italic: true, color: C.accent4 });
  s.addNotes(
    "A wrong file is worse than a late one, so every file goes through two checks.\n\n" +
    "First the whole file gets a fingerprint. The same file sent twice has the same fingerprint, so the repeat is skipped and logged.\n\n" +
    "A new file is compared row by row, keyed on day, product, platform and city. Unchanged rows are left alone. A changed row is updated and the old " +
    "and new values are logged. A new row is added. A row missing from the new file is kept, and a person is asked.\n\n" +
    "So if someone uploads Zepto twice, or Zepto re-sends a corrected file, nothing is counted twice, and you can always see which file changed which number.");
}

// ---------------- 15. Every number comes from a calculation (ADR-0001) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "Appendix: how it's built" });
  s.addText("Every number comes from a calculation", { placeholder: "title" });
  const cols = [
    ["Code computes", ["Alerts", "₹ at risk", "Demand", "The production suggestion"], "Each one can be traced and re-run.", C.accent2, false],
    ["A model may, later", ["Turn a typed question into a query", "Write the sentence around the result"], "Typed questions are a later, optional stage.", C.accent4, true],
    ["A model never", ["Reads the data and states a number", "Makes the forecast"], "Its numbers can't be trusted, and nobody could check them.", C.accent1, false],
  ];
  cols.forEach(([h, items, foot, col, later], i) => {
    const x = 0.5 + i * 3.07;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.15, w: 2.86, h: 2.15, rectRadius: 0.08,
      fill: { color: later ? C.background1 : C.background2 },
      line: later ? { color: THEME.colors.accent4, width: 1.25, dashType: "dash" } : { type: "none" }, objectName: h });
    T(s, h, { x: x + 0.18, y: 1.25, w: 2.5, h: 0.4, fontSize: 17, bold: true, color: col });
    T(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })),
      { x: x + 0.18, y: 1.7, w: 2.55, h: 1.0, valign: "top", fontSize: 12, paraSpaceAfter: 3 });
    T(s, foot, { x: x + 0.18, y: 2.72, w: 2.55, h: 0.5, valign: "top", fontSize: 10, italic: true, color: C.accent4 });
  });
  // the later flow
  T(s, "IF A MODEL IS ADDED LATER", { x: 0.5, y: 3.48, w: 4, h: 0.22, fontSize: 10, bold: true, color: C.accent4 });
  const flow = [
    ["Typed question", C.background2, C.text2],
    ["Model writes the query", C.background2, C.text2],
    ["Query runs on your data: the numbers", C.text2, C.background1],
    ["Model writes the sentence, numbers copied", C.background2, C.text2],
    ["Answer, with the query shown", C.background2, C.text2],
  ];
  const W = 1.62, G = 0.225;
  flow.forEach(([t, fill, ink], i) => {
    const x = 0.5 + i * (W + G);
    box(s, { x, y: 3.78, w: W, h: 0.62, fill: { color: fill }, objectName: `flow ${i + 1}` });
    T(s, t, { x: x + 0.06, y: 3.78, w: W - 0.12, h: 0.62, align: "center", valign: "middle", fontSize: 10.5, bold: i === 2, color: ink });
    if (i < flow.length - 1) arrow(s, x + W + 0.02, 4.09, G - 0.04, THEME.colors.accent4);
  });
  T(s, "Code checks every number in the sentence against the query result. If one doesn't match, the answer is not shown.",
    { x: 0.5, y: 4.55, w: 9, h: 0.4, fontSize: 12, bold: true, color: C.accent1 });
  s.addNotes(
    "Decisions here cost money: what to dispatch, what to produce, which PO to chase. Language models are weak with numbers: they round, add wrongly or invent a figure.\n\n" +
    "So plain code computes every number: alerts, money at risk, demand, the production suggestion. Each one can be traced to a line of code or a query and re-run.\n\n" +
    "In the demo there is no AI at all. The six questions each run the query shown under the answer.\n\n" +
    "If typed questions are added later, the model only writes the query and the sentence. The numbers come from the query, and code checks the sentence against them. " +
    "The model gets a read-only login, and never makes the forecast.");
}

// ---------------- 16. ₹ at risk is valued at MRP for now (ADR-0002) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "Appendix: how it's built" });
  s.addText("₹ at risk is valued at MRP for now", { placeholder: "title" });
  // Worked example: the top alert after the fetch
  box(s, { x: 0.5, y: 1.15, w: 4.3, h: 2.95, fill: { color: C.background2 }, objectName: "worked example" });
  T(s, "Top alert: Peri Peri, Blinkit, Bengaluru", { x: 0.7, y: 1.25, w: 3.95, h: 0.3, fontSize: 12, bold: true, color: C.text2 });
  T(s, "₹94,241", { x: 0.7, y: 1.55, w: 3.95, h: 0.62, fontSize: 36, bold: true, color: C.accent1, fontFace: THEME.headFontFace });
  T(s, "about ₹5,544 of sales a day at MRP × (3 days out + the next 14 days)",
    { x: 0.7, y: 2.17, w: 3.95, h: 0.45, fontSize: 12, color: C.text1, valign: "top" });
  // split bar, to scale: 16,631 of 94,241
  const BX = 0.7, BW = 3.9, lostW = BW * 16631 / 94241;
  s.addShape(pres.shapes.RECTANGLE, { x: BX, y: 2.75, w: lostW, h: 0.38, fill: { color: C.accent1 }, line: { type: "none" }, objectName: "lost so far" });
  s.addShape(pres.shapes.RECTANGLE, { x: BX + lostW, y: 2.75, w: BW - lostW, h: 0.38, fill: { color: C.accent3 }, line: { type: "none" }, objectName: "at risk from today" });
  T(s, [
    { text: "₹16,631", options: { bold: true, color: C.accent1, breakLine: true } },
    { text: "lost so far", options: { color: C.text1 } },
  ], { x: BX, y: 3.2, w: 1.3, h: 0.45, fontSize: 11, valign: "top" });
  T(s, [
    { text: "₹77,610", options: { bold: true, color: C.accent6, breakLine: true } },
    { text: "at risk from today, if nobody acts", options: { color: C.text1 } },
  ], { x: BX + lostW + 0.1, y: 3.2, w: BW - lostW - 0.1, h: 0.45, fontSize: 11, valign: "top", align: "right" });
  T(s, "Sample data from the demo, after the fetch.", { x: 0.7, y: 3.75, w: 3.9, h: 0.25, fontSize: 9.5, italic: true, color: C.accent4 });

  // How each alert is valued
  T(s, "How each alert is valued today", { x: 5.1, y: 1.15, w: 4.4, h: 0.3, fontSize: 13, bold: true, color: C.text2 });
  const hdr = (t) => ({ text: t, options: { bold: true, color: THEME.colors.lt1, fill: { color: THEME.colors.dk2 } } });
  s.addTable([[hdr("Alert"), hdr("₹ at risk today")],
    ["Out of stock", "normal daily sales × (days out + 14) × MRP"],
    ["Low stock", "sales the shelf would miss over 14 days × MRP"],
    ["Near expiry", "units that won't sell before the cut-off × MRP"],
    ["PO at risk", "PO quantity × MRP"],
  ].map((r, i) => i === 0 ? r : r.map((c, j) => ({ text: c, options: { bold: j === 0, color: THEME.colors.dk1 } }))), {
    x: 5.1, y: 1.5, w: 4.4, colW: [1.2, 3.2], fontSize: 10.5, fontFace: "+mn-lt", rowH: 0.43, valign: "middle",
    border: { type: "solid", pt: 0.75, color: THEME.colors.accent5 }, fill: { color: THEME.colors.lt1 }, margin: 0.06,
    objectName: "valuation rules",
  });
  T(s, "MRP overstates the loss, but it ranks the alerts in the right order: platform margins sit in a narrow band (22–28% in the sample).",
    { x: 5.1, y: 3.7, w: 4.4, h: 0.5, fontSize: 10.5, color: C.text1, valign: "top" });

  // Now vs later
  const stages = [
    ["To start", "At MRP, and labelled \"at MRP\""],
    ["With your real terms", "What Lickles receives, loss shown apart"],
    ["Later", "Profit per pack, with your cost to make"],
  ];
  stages.forEach(([h, b], i) => {
    const x = 0.5 + i * 3.07;
    box(s, { x, y: 4.33, w: 2.86, h: 0.65, fill: { color: i === 0 ? C.text2 : C.background2 }, objectName: h });
    T(s, [
      { text: h, options: { bold: true, fontSize: 12, color: i === 0 ? C.accent3 : C.accent1, breakLine: true } },
      { text: b, options: { fontSize: 10.5, color: i === 0 ? C.background1 : C.text1 } },
    ], { x: x + 0.15, y: 4.33, w: 2.6, h: 0.65, valign: "middle" });
    if (i < 2) arrow(s, x + 2.88, 4.655, 0.17, THEME.colors.accent4);
  });
  s.addNotes(
    "If asked how one alert reaches that much: 'Normal daily sales times the days already out plus the next 14 days, at MRP, if nobody acts. " +
    "On your data we'll show it after the platform's margin too.'\n\n" +
    "For Peri Peri on Blinkit, Bengaluru: about ₹5,544 a day at MRP, times 17 days, is ₹94,241. ₹16,631 of that is already lost; ₹77,610 is still at risk from today.\n\n" +
    "Why MRP: we don't have your selling prices or platform margins yet, and MRP is the same for every platform, so it ranks the alerts correctly. " +
    "We say 'at MRP' everywhere so nobody mistakes it for profit. In the sample, the opening ₹3.62 lakh at MRP is about ₹2.67 lakh after platform margins.\n\n" +
    "Margins, costs, batch sizes and lead times stay labelled as assumptions until you give us the real ones.");
}

// ---------------- 17. What it costs, and who can touch it (ADR-0003) ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "Appendix: how it's built" });
  s.addText("What it costs, and who can touch it", { placeholder: "title" });
  const stats = [
    ["₹793", "a month: idle plus 30 morning runs ($8.58)", C.text2],
    ["₹20", "one full morning run, five portals ($0.21)", C.accent2],
    ["₹201", "a month if no run ever happened ($2.18)", C.accent4],
  ];
  stats.forEach(([big, small, col], i) => {
    const y = 1.15 + i * 1.0;
    box(s, { x: 0.5, y, w: 3.6, h: 0.88, fill: { color: C.background2 }, objectName: `cost ${i + 1}` });
    T(s, big, { x: 0.68, y, w: 1.3, h: 0.88, valign: "middle", fontSize: 30, bold: true, color: col, fontFace: THEME.headFontFace });
    T(s, small, { x: 2.0, y, w: 2.0, h: 0.88, valign: "middle", fontSize: 11, color: C.text1 });
  });
  T(s, "Paid by you, straight to AWS. Before tax, on assumed file sizes; prices for Mumbai checked 19 Dec 2026. Not the building fee.",
    { x: 0.5, y: 4.2, w: 3.6, h: 0.75, fontSize: 10, italic: true, color: C.accent4, valign: "top" });

  const cards = [
    ["You own it", "The AWS account is in your name, in Mumbai, so the data stays in India. If we stop working together, it keeps running."],
    ["Our access is removable", "A role with two-step login, never ownership. You can remove it in one click."],
    ["Portal logins locked away", "Only if the robot is switched on: encrypted, each readable only by its own portal's robot. Never in code, email or chat."],
    ["Everything is logged", "Every run, upload and changed row, with who and when. Two email alarms: a run failed, or never started."],
  ];
  cards.forEach(([h, b], i) => {
    const x = 4.45 + (i % 2) * 2.55, y = 1.15 + Math.floor(i / 2) * 1.5;
    box(s, { x, y, w: 2.45, h: 1.38, fill: { color: i === 0 ? C.text2 : C.background2 }, objectName: h });
    T(s, [
      { text: h, options: { bold: true, fontSize: 13, color: i === 0 ? C.accent3 : C.text2, breakLine: true } },
      { text: b, options: { fontSize: 11, color: i === 0 ? C.background1 : C.text1 } },
    ], { x: x + 0.15, y: y + 0.1, w: 2.15, h: 1.2, valign: "top", paraSpaceAfter: 4 });
  });
  s.addNotes(
    "Nothing runs all day, so the AWS bill is small: about ₹793 a month for the full automated system, before tax. " +
    "The database is most of each run's cost, so the real figure depends on your file sizes; we confirm it on your real files. " +
    "This is the AWS bill, paid by you directly. It is not my fee.\n\n" +
    "Ownership: everything is created in your name. I get a role with two-step login that you can remove at any time. " +
    "At the start I never get a portal password; your team downloads the files as today.\n\n" +
    "Alarms: one email if a run fails, and one if no run started by 07:15, because a job that never starts sends no error.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
