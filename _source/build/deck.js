// Builds Lickles_Pilot_Deck.pptx (9 slides). Content from call-prep A5,
// with the sample figures taken from the working demo.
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
pres.title = "2-week pilot proposal";
pres.author = "Sahil Sadhwani";
const C = pres.SchemeColor;

const FOOT = "Pilot proposal for Lickles  |  Dec 2026";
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
    "why is someone still pasting CSVs into the tracker? Listen. The answer decides the pilot scope.");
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
    "Switch to the browser here (http://localhost:8600, Today tab) and run the 4-minute script in " +
    "Lickles_Demo_Script.pdf, then come back to slide 5.\n\n" +
    "The beat to land: Today starts at 3.62 lakh rupees at risk in 18 alerts, on data up to the 17th. Fetch yesterday's files, " +
    "click See today, and stay quiet while the total counts down to 2.33 lakh in 5 alerts. Yesterday's files show 14 shelves " +
    "were restocked, so those alerts closed by themselves; what's left still needs a person.\n\n" +
    "If she asks for the dashboard itself: 'Yes, later. For two weeks the same numbers go into your tracker and onto " +
    "your phone, so we prove them on your data first. The dashboard is a separate, fixed quote after that.'\n\n" +
    "If the demo fails, this slide is the fallback: the screenshot is the app, and the morning message is what lands on " +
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
  T(s, "Made-up sample data. The pilot measures these on your own sales, then tests one change in one city.",
    { x: 0.5, y: 4.8, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent4 });
  s.addNotes(
    "You said: if your product shows at the top of the search, it sells. This is that idea, measured.\n\n" +
    "On the sample data, being in the top 2 results sells 46% more than a normal day. A stockout costs twice: " +
    "the days you're out, and about 16% lower sales for the five days after while rank recovers.\n\n" +
    "In the demo this is the Grow sales tab. Its what-if turns this into money: ads or a discount, shown as profit per pack after the platform's " +
    "margin and your cost to make, not just extra units. A 10% discount can sell more packs and still lose money.\n\n" +
    "Be clear the numbers are planted in made-up data. On her data the first job is to measure them, and the honest " +
    "check is a test: change one city for two weeks, keep a similar city as the control.\n\n" +
    "Ask: where do you see search rank and ad spend by city today, and can it be exported daily? " +
    "What does a pack cost you to make, and what margin does each platform take?");
}

// ---------------- 6. How it works ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The solution" });
  s.addText("How it works", { placeholder: "title" });
  const col = (x, w, items, fill, color, y0 = 1.25, h = 2.6) => {
    const n = items.length, gap = 0.12, bh = (h - gap * (n - 1)) / n;
    items.forEach((t, i) => {
      const y = y0 + i * (bh + gap);
      box(s, { x, y, w, h: bh, fill: { color: fill }, objectName: t.replace(/\n/g, " ") });
      T(s, t, { x: x + 0.08, y, w: w - 0.16, h: bh, align: "center", valign: "middle", fontSize: 13, color, bold: i === -1 });
    });
  };
  col(0.5, 1.6, ["Portal exports", "Warehouse stock\nand batches", "POs and invoices"], C.background2, C.text2);
  arrow(s, 2.15, 2.55, 0.35, THEME.colors.accent4);
  col(2.55, 1.5, ["Check, clean, combine\n\nOne code per product"], C.accent2, C.background1);
  arrow(s, 4.1, 2.55, 0.35, THEME.colors.accent4);
  col(4.5, 1.4, ["Database\n\nYour data, your account"], C.text2, C.background1);
  arrow(s, 5.95, 2.55, 0.35, THEME.colors.accent4);
  col(6.35, 1.5, ["Forecast and rules\n\nAlerts and production suggestion"], C.accent1, C.background1);
  arrow(s, 7.9, 2.55, 0.35, THEME.colors.accent4);
  col(8.3, 1.2, ["Google Sheet", "Morning message", "Dashboard\n(later)"], C.background2, C.text2);
  const notes = [
    "Pilot: your team drops the files, no passwords. Later: a robot fetches each report, with your OK",
    "Every number comes from a calculation, never from an AI guess",
  ];
  notes.forEach((t, i) => {
    const y = 4.1 + i * 0.42;
    dot(s, 0.5, y + 0.03, 0.28, C.accent2, "✓", C.background1);
    T(s, t, { x: 0.95, y, w: 8.5, h: 0.34, valign: "middle" });
  });
  s.addNotes(
    "1. Your portal exports, warehouse stock and PO list all go into one place.\n" +
    "2. Each file is checked and cleaned, and every platform's product code is matched to one Lickles code.\n" +
    "3. Everything is stored in a database that you own.\n" +
    "4. Ordinary maths, not AI guesswork, estimates demand, raises the alerts and suggests what to produce.\n" +
    "5. Your team sees it in the Google Sheet they already use; later they can ask questions in plain language.\n\n" +
    "For the pilot the database is a Google Sheet, and the dashboard from the demo and the assistant are not built. " +
    "Both read from the same calculations, so they can be added later without rebuilding anything. Say so if asked.\n" +
    "Automatic collection from the portals comes after the pilot: scheduled email reports first, then the fetch " +
    "robot you saw in the demo, only with your OK and a check of each portal's terms, one portal at a time. " +
    "Logins and OTPs go in a secrets store, never in the code.");
}

// ---------------- 7. System architecture ----------------
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The solution" });
  s.addText("System architecture", { placeholder: "title" });
  // Six columns. Top row runs in the pilot; the box under each one plugs into it later.
  const W = [1.3, 1.2, 1.3, 1.25, 1.3, 1.45], GAP = 0.216;
  const X = W.map((_, i) => 0.5 + W.slice(0, i).reduce((a, b) => a + b + GAP, 0));
  const mid = (i) => X[i] + W[i] / 2;
  const TOP = 1.75, TOP_H = 1.1, LOW = 3.5, LOW_H = 1.0;
  const GREY = THEME.colors.accent4;
  const line = (o, l) => s.addShape(pres.shapes.LINE, { w: 0, h: 0, ...o, line: { color: GREY, width: 1.75, ...l } });
  const node = (i, y, h, head, sub, fill, color, subColor) => {
    box(s, { x: X[i], y, w: W[i], h, fill: { color: fill }, objectName: head });
    T(s, [
      { text: head, options: { bold: true, fontSize: 12, color, breakLine: true } },
      { text: sub, options: { fontSize: 11, color: subColor || color } },
    ], { x: X[i] + 0.05, y, w: W[i] - 0.1, h, align: "center", valign: "middle" });
  };
  const later = (i, head, sub) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: X[i], y: LOW, w: W[i], h: LOW_H, rectRadius: 0.08,
      fill: { color: C.background1 }, line: { color: GREY, width: 1.25, dashType: "dash" }, objectName: `later: ${head}` });
    T(s, [
      { text: head, options: { bold: true, fontSize: 12, color: C.text2, breakLine: true } },
      { text: sub, options: { fontSize: 11, color: C.text1 } },
    ], { x: X[i] + 0.05, y: LOW, w: W[i] - 0.1, h: LOW_H, align: "center", valign: "middle" });
  };

  // The client's own account: everything in the pilot sits inside it.
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: X[1] - 0.11, y: 1.15, w: 9.5 - X[1] + 0.11, h: 1.83, rectRadius: 0.08,
    fill: { color: C.background2 }, line: { color: C.accent5, width: 1 }, objectName: "your Google account" });
  T(s, "The pilot: inside your own Google account", { x: X[1], y: 1.2, w: 3.6, h: 0.28, bold: true, fontSize: 12,
    color: C.accent2 });

  const half = (TOP_H - 0.1) / 2, y2 = TOP + half + 0.1;
  node(0, TOP, half, "5 portals", "sales exports", C.accent5, C.text2);
  node(0, y2, half, "Your sheets", "stock, batches, POs", C.accent5, C.text2);
  node(1, TOP, TOP_H, "Drop folder", "Your team adds the files. No passwords", C.background1, C.text2, C.text1);
  node(2, TOP, TOP_H, "Check and clean", "One product code. Bad files rejected", C.accent2, C.background1);
  node(3, TOP, TOP_H, "Combined table", "A Google Sheet you own", C.text2, C.background1);
  node(4, TOP, TOP_H, "Calculations", "Alerts and what to make. No AI guesses", C.accent1, C.background1);
  node(5, TOP, half, "Your tracker", "updated by 10 am", C.background1, C.text2, C.text1);
  node(5, y2, half, "Morning message", "on your phone", C.background1, C.text2, C.text1);

  const flow = (i, y) => line({ x: X[i] + W[i] + 0.02, y, w: GAP - 0.04 }, { endArrowType: "triangle" });
  flow(0, TOP + half / 2); flow(0, y2 + half / 2);
  [1, 2, 3].forEach((i) => flow(i, TOP + TOP_H / 2));
  flow(4, TOP + half / 2); flow(4, y2 + half / 2);

  // Feedback loop: what the team marks done goes back into the table.
  const LOOP = 1.55;
  line({ x: mid(5), y: LOOP, h: TOP - LOOP });
  line({ x: mid(3), y: LOOP, w: mid(5) - mid(3) });
  line({ x: mid(3), y: LOOP, h: TOP - LOOP - 0.02 }, { endArrowType: "triangle" });
  T(s, "Your team's PO and slot updates", { x: mid(3), y: 1.2, w: mid(5) - mid(3), h: 0.28, align: "center",
    fontSize: 11, color: C.text1 });

  // Later row
  T(s, "Later, each with your OK", { x: 0.5, y: 3.12, w: 1.95, h: 0.28, bold: true, fontSize: 12, color: C.text2 });
  later(0, "Secrets store", "Logins and OTPs, never in code");
  later(1, "Fetch robot", "Replaces the daily download");
  later(2, "More inputs", "Ads, search rank, your costs");
  later(3, "Database", "When a sheet gets too small");
  later(4, "Profit model", "Profit per pack, tested forecast");
  later(5, "Dashboard", "And plain-language questions");
  line({ x: X[0] + W[0] + 0.02, y: LOW + LOW_H / 2, w: GAP - 0.04 }, { endArrowType: "triangle" });
  [1, 2, 3, 4, 5].forEach((i) =>
    line({ x: mid(i), y: TOP + TOP_H + 0.03, h: LOW - TOP - TOP_H - 0.05 }, { beginArrowType: "triangle", dashType: "dash" }));
  T(s, "Solid boxes are the 2-week pilot. Dashed boxes plug into the same flow later.",
    { x: 0.5, y: 4.72, w: 9, h: 0.3, fontSize: 12, italic: true, color: C.accent4 });
  s.addNotes(
    "This is the technical version of the last slide. Skip it unless she or someone technical asks how it's built.\n\n" +
    "Read the top row left to right: your team drops the portal exports and your stock and PO sheets into one folder. " +
    "A small script checks and cleans each file and matches product codes. If a portal changes its layout, the file is " +
    "rejected and flagged, never mixed in. Clean rows go into one table, the calculations run on it, and the result lands " +
    "in your tracker and on your phone.\n\n" +
    "The line on top: when your team marks a PO shipped or a slot booked, it goes back into the table, so the next " +
    "list is already up to date.\n\n" +
    "All of the pilot lives in your Google account. If we stop working together, it's still yours and it keeps running.\n\n" +
    "Bottom row: nothing here is in the pilot. Each one connects to a box that already exists. Scheduled email reports " +
    "come before the robot where a portal offers them. The robot, its logins and the database need a small server, " +
    "set up in your name and quoted separately.\n\n" +
    "If asked about the demo: it runs on my laptop on made-up data, with the same steps (robot, checks, calculations, " +
    "screen). It's not the pilot setup.");
}

// ---------------- 8. The 2-week pilot ----------------
pres.addSection({ title: "The pilot" });
{
  const s = pres.addSlide({ masterName: "LIGHT", sectionTitle: "The pilot" });
  s.addText("The 2-week pilot", { placeholder: "title" });
  box(s, { x: 0.5, y: 1.25, w: 3.0, h: 2.45, fill: { color: C.text2 }, objectName: "price" });
  T(s, "₹20,000", { x: 0.7, y: 1.45, w: 2.6, h: 0.9, fontSize: 44, bold: true, color: C.background1,
    fontFace: THEME.headFontFace });
  T(s, "Half to start, half when it hits the target. Miss the target, skip the second half.",
    { x: 0.7, y: 2.35, w: 2.6, h: 1.2, valign: "top", color: C.accent5 });
  const rows = [
    ["Scope", "Daily combined view, three alerts, weekly production suggestion for your top 5 SKUs"],
    ["Success", "Tracker update under 10 minutes a day. Alerts in the sheet by 10 am on 9 of 10 working days"],
    ["From you", "One export from each portal, a copy of the tracker, one contact for 15 minutes a day"],
  ];
  rows.forEach(([h, b], i) => {
    const y = 1.25 + i * 0.85;
    T(s, h, { x: 3.85, y, w: 1.3, h: 0.7, valign: "top", bold: true, color: C.accent1, fontSize: 16 });
    T(s, b, { x: 5.15, y, w: 4.35, h: 0.75, valign: "top" });
  });
  const weeks = [
    ["Week 1", "Your exports in, combined view live in your sheet"],
    ["Week 2", "Alerts and production suggestion live, results review"],
  ];
  weeks.forEach(([h, b], i) => {
    const x = 0.5 + i * 4.6;
    box(s, { x, y: 4.0, w: 4.4, h: 0.85, fill: { color: i === 0 ? C.background2 : C.accent5 }, objectName: h });
    T(s, [{ text: h + "   ", options: { bold: true, color: C.text2 } }, { text: b, options: { color: C.text1 } }],
      { x: x + 0.2, y: 4.0, w: 4.0, h: 0.85, valign: "middle" });
  });
  s.addNotes(
    "Say the price once, plainly, then stop talking and wait.\n\n" +
    "If they push back, keep the price and cut the scope: ₹12,000 for two platforms first, the rest after. " +
    "Do not go to free: a free pilot gets no attention from their team.\n\n" +
    "If they ask about later: running and maintaining it is roughly ₹10,000 to ₹15,000 a month; " +
    "bigger builds are quoted separately after the pilot.");
}

// ---------------- 9. After the pilot ----------------
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "The pilot" });
  s.addText("After the pilot", { placeholder: "title" });
  const stones = [
    ["Pilot", "2 weeks", "Daily view, alerts, production suggestion", true],
    ["Month 1", "No downloading", "Scheduled reports, then the fetch robot, one portal at a time", false],
    ["Month 2", "Profit per pack", "Real forecast, ads and discounts judged on your costs, tested in one city", false],
    ["Month 3", "Production link", "Batch sizes weighed against expiry; the dashboard if you want it", false],
  ];
  stones.forEach(([h, sub, b, on], i) => {
    const x = 0.5 + i * 2.3;
    box(s, { x, y: 1.3, w: 2.1, h: 1.95, fill: { color: on ? C.accent1 : C.background1 }, objectName: h });
    T(s, h, { x: x + 0.15, y: 1.42, w: 1.8, h: 0.4, bold: true, fontSize: 18, color: on ? C.background1 : C.text2 });
    T(s, sub, { x: x + 0.15, y: 1.82, w: 1.8, h: 0.35, bold: true, fontSize: 14, color: on ? C.accent3 : C.accent1 });
    T(s, b, { x: x + 0.15, y: 2.2, w: 1.8, h: 0.95, valign: "top", fontSize: 13, color: on ? C.background1 : C.text1 });
    if (i < stones.length - 1) arrow(s, x + 2.1, 2.27, 0.2, C.accent5);
  });
  T(s, [
    { text: "Next step: ", options: { bold: true, color: C.accent3 } },
    { text: "send one export from each portal and a copy of the tracker. We start Monday 22 Dec.",
      options: { color: C.background1 } },
  ], { x: 0.5, y: 3.6, w: 9, h: 0.8, fontSize: 20 });
  s.addNotes(
    "Do not price months 1 to 3 tonight. Each phase gets its own scope and price after the pilot results.\n\n" +
    "Close: 'Can you send me one export from each portal and a copy of the tracker by tomorrow evening? " +
    "I'll confirm the scope in writing the same day and we start Monday. Who should I send the one-page pilot note to?'");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
