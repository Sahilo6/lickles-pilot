/* Lickles ops. Plain JS, no build step. Every number shown comes from the API. */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const NF0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const NF1 = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const NF2 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const NF4 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 4 });
const int = (v) => (v == null ? "" : NF0.format(Math.round(v)));
const kg = (v) => (v == null ? "" : NF1.format(v));
const rs = (v) => (v == null ? "" : "₹" + NF0.format(Math.round(v)));
const pct = (v, d = 1) => (v == null ? "" : (v * 100).toFixed(d) + "%");
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const parts = (iso) => String(iso).slice(0, 10).split("-").map(Number);
const dShort = (iso) => { if (!iso) return ""; const [, m, d] = parts(iso); return `${d} ${MON[m - 1]}`; };
const dLong = (iso) => { if (!iso) return ""; const [y, m, d] = parts(iso); return `${d} ${MON[m - 1]} ${y}`; };
const signed = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + NF0.format(Math.abs(Math.round(v)));

const PILL = { red: "p-red", yellow: "p-amb", green: "p-grn", grey: "p-grey", none: "p-none" };
function pill(st, withWhy = false) {
  if (!st) return "";
  const cls = PILL[st.colour] || "p-grey";
  const why = st.why ? esc(st.why) : "";
  return `<span class="pill ${cls}"${why ? ` title="${why}"` : ""}>${esc(st.word)}</span>` +
    (withWhy && why ? `<span class="why">${why}</span>` : "");
}
const stCell = (st) => (st && st.colour !== "none" ? ` st-${st.colour}` : "");

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = `${r.status}`;
    try { const j = await r.json(); msg = j.detail || msg; } catch (e) { /* not json */ }
    const err = new Error(msg); err.status = r.status; throw err;
  }
  return r.json();
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
const debounce = (fn, ms = 350) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

let toastTimer;
function toast(msg, bad = false) {
  const t = $("#toast");
  t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 4200);
}

/* ------------------------------------------------------------------ app state */
let ST = null;                       // /api/state
const cache = { tracker: {}, checks: null, portals: null, portalData: null };
const planIn = { target: null, case_size: null, through: null };
const trackIn = { year: null, month: null, measure: "units" };
const matIn = { mode: "plan", packets: {}, apply_loss: true, stock: {}, showAll: false };
let fetchRunning = false;
const TABS = ["today", "tracker", "plan", "materials", "fetch", "checks"];
let pendingScroll = null;          // an id to scroll to once a tab has drawn

async function loadState() {
  ST = await api("/api/state");
  const c = ST.checks || {};
  const dropped = ST.dropped || [];
  $("#through-chip").innerHTML = `Sales to <b>${esc(dLong(ST.data_through))}</b>` + (dropped.length ? ` <a class="chip-dropped" href="#checks">dropped</a>` : "");
  $("#through-chip").title = dropped.length ? "The app runs on the workbooks dropped on the Sheet check tab." : "Latest day of sales in the app";
  if (planIn.target == null) planIn.target = ST.defaults.target;
  if (planIn.case_size == null) planIn.case_size = ST.defaults.case_size;
  if (planIn.through && planIn.through > ST.data_through) planIn.through = null;
  renderLegends();
  renderFetchBar();
  renderBatches();
}

function invalidate() { cache.tracker = {}; cache.portals = null; cache.portalData = null; }

function renderLegends() {
  const body = ST.legend.map((g) => `
    <div class="legend-group"><h3>${esc(g.group)}</h3><ul>
      ${g.rules.map(([colour, word, text]) => `<li>${pill({ colour, word })}<span class="t">${esc(text)}</span></li>`).join("")}
    </ul></div>`).join("");
  const html = `<summary>What the colours mean</summary><div class="legend-body">${body}
    <p class="legend-foot">The limits for the sales trend (5% and 20%) and the production call (2 and 5 points) are proposed. They wait for you to confirm them, and they are settings, so they can change.</p></div>`;
  $$(".legend-panel").forEach((d) => { const open = d.open; d.innerHTML = html; d.open = open; });
}

/* ------------------------------------------------------------------ routing */
function route() {
  let tab = (location.hash || "#today").slice(1);
  if (!TABS.includes(tab)) tab = "today";
  document.body.dataset.route = tab;
  $$(".view").forEach((v) => v.classList.toggle("on", v.id === "view-" + tab));
  $$(".tab").forEach((a) => (a.dataset.tab === tab ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  document.title = ({ today: "Today", fetch: "Portal fetch", tracker: "Daily sales tracker", plan: "Production plan", materials: "Raw material calculator", checks: "Sheet check" }[tab]) + " · Lickles ops";
  show(tab);
}
function show(tab) {
  if (!ST) return;
  ({ today: showToday, fetch: showFetch, tracker: showTracker, plan: showPlan, materials: showMaterials, checks: showChecks }[tab])()
    .then(scrollPending)
    .catch((e) => toast("Could not load this tab: " + e.message, true));
}
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
function scrollPending() {
  if (!pendingScroll) return;
  const el = document.getElementById(pendingScroll); pendingScroll = null;
  if (el) el.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
}
const current = () => document.body.dataset.route;

/* ------------------------------------------------------------------ today */
const SEV = { red: 0, yellow: 1, grey: 2, green: 3 };
const names = (rows, max = 4) => {
  const n = rows.map((r) => r.label);
  if (n.length <= max) return n.length > 1 ? `${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}` : (n[0] || "");
  return `${n.slice(0, max).join(", ")} and ${n.length - max} more`;
};
const plural = (n, one, many) => `${int(n)} ${n === 1 ? one : many}`;
function daysOld(iso) {
  const [y, m, d] = parts(iso);
  const t = new Date(); t.setHours(0, 0, 0, 0);
  return Math.round((t - new Date(y, m - 1, d)) / 864e5);
}

async function showToday() {
  const age = daysOld(ST.data_through);
  const ago = age <= 0 ? "today" : age === 1 ? "yesterday" : `${int(age)} days ago`;
  $("#today-data").innerHTML = `<div class="today-data-text"><strong>Sales in the app run to ${esc(dLong(ST.data_through))}</strong>
      <span class="muted">That is ${esc(ago)}. ${int(ST.units)} Blinkit units since ${esc(dLong(ST.data_from))}.${age > 1 ? " Fetch now brings in the newer days." : ""}</span></div>
    <a class="btn leaf" href="#fetch">Open Portal fetch</a>`;

  const last = (ST.months || [])[ST.months.length - 1];
  const tKey = last ? `${last.year}-${last.month}` : null;
  const [T, P, M] = await Promise.all([
    tKey ? (cache.tracker[tKey] || api(`/api/tracker?year=${last.year}&month=${last.month}`).then((x) => (cache.tracker[tKey] = x))) : null,
    api("/api/plan?" + planQuery()),
    post("/api/materials", matBody()),
  ]);
  const items = [];
  const worst = (rows, get) => rows.reduce((w, r) => (SEV[get(r).colour] < SEV[w] ? get(r).colour : w), "green");
  const colourOf = (st) => (st && st.colour) || "none";

  // 1. Sales trend
  if (T) {
    const off = T.rows.filter((r) => ["red", "yellow"].includes(colourOf(r.trend && r.trend.status)));
    const w = T.trend_window || {};
    const span = w.recent_from ? `${dShort(w.recent_from)} to ${dShort(w.recent_to)} against the 7 days before` : "the last 7 days against the 7 before";
    if (off.length) {
      const c = worst(off, (r) => r.trend.status);
      items.push({ c, word: c === "red" ? "Falling" : "Slipping", title: `${plural(off.length, "SKU is", "SKUs are")} selling less`,
        detail: `${names(off.map((r) => ({ label: `${r.label} (${r.trend.change != null ? (r.trend.change * 100).toFixed(0) + "%" : "down"})` })))}. ${span}.`,
        href: "#tracker", scroll: "tracker-panel", go: "Open the sales tracker" });
    } else {
      items.push({ c: "green", word: "Steady or rising", title: "No SKU is selling less", detail: `All ${int(T.rows.length)} SKUs, ${span}.`,
        href: "#tracker", scroll: "tracker-panel", go: "Open the sales tracker" });
    }
  }
  // 2. Pouches against the packaging order
  const K = P.packaging;
  const short = K.rows.filter((r) => colourOf(r.status) === "red"), tight = K.rows.filter((r) => colourOf(r.status) === "yellow");
  if (short.length) {
    const words = [...new Set(short.map((r) => r.status.word))].join(" or ");
    const wordsLow = words.replace(/^\w/, (ch) => ch.toLowerCase());
    items.push({ c: "red", word: short[0].status.word, title: `${plural(short.length, "SKU does", "SKUs do")} not have enough pouches ordered`,
      detail: `${names(short)}: ${wordsLow}.${tight.length ? ` ${plural(tight.length, "more is", "more are")} tight.` : ""} Against the packaging order (PI) for ${int(P.packets)} packets.`,
      href: "#plan", scroll: "pack-panel", go: "See the pouches" });
  } else if (tight.length) {
    items.push({ c: "yellow", word: "Tight", title: `${plural(tight.length, "SKU has", "SKUs have")} few spare pouches`, detail: `${names(tight)}. Against the packaging order (PI) for ${int(P.packets)} packets.`,
      href: "#plan", scroll: "pack-panel", go: "See the pouches" });
  } else {
    items.push({ c: "green", word: "Covered", title: "Every SKU has pouches ordered", detail: `Against the packaging order (PI) for ${int(P.packets)} packets.`, href: "#plan", scroll: "pack-panel", go: "See the pouches" });
  }
  // 3. Materials to buy
  const KIND = { seasoning: " seasoning", chip_roll: " chip roll", makhana_roll: " makhana roll" };
  const O = M.order, allO = [...O.seasoning, ...O.raw, ...O.chip_rolls, ...O.makhana_rolls].map((o) => ({ ...o, label: o.label + (KIND[o.kind] || "") }));
  const now = allO.filter((o) => colourOf(o.status) === "red"), feb = allO.filter((o) => colourOf(o.status) === "yellow"), hold = allO.filter((o) => o.hold);
  const matTail = `${feb.length ? ` ${plural(feb.length, "more is", "more are")} needed for February.` : ""}${hold.length ? ` ${names(hold)} ${hold.length === 1 ? "has" : "have"} no stock figure, so no order can be worked out.` : ""}`;
  if (now.length) {
    items.push({ c: "red", word: "Buy now", title: `${plural(now.length, "item", "items")} to buy for January`, detail: `${names(now, 5)}.${matTail}`,
      href: "#materials", scroll: "order-panel", go: "See what to order" });
  } else if (feb.length || hold.length) {
    items.push({ c: feb.length ? "yellow" : "grey", word: feb.length ? "Buy for February" : "No stock figure", title: feb.length ? `${plural(feb.length, "item", "items")} to buy for February` : "A stock figure is missing",
      detail: matTail.trim(), href: "#materials", scroll: "order-panel", go: "See what to order" });
  } else {
    items.push({ c: "green", word: "Covered", title: "Stock covers January and February", detail: "For the packets in the production plan.", href: "#materials", scroll: "order-panel", go: "See what to order" });
  }
  // 4. Production call
  const offPlan = P.rows.filter((r) => ["red", "yellow"].includes(colourOf(r.call)));
  if (offPlan.length) {
    items.push({ c: worst(offPlan, (r) => r.call), word: worst(offPlan, (r) => r.call) === "red" ? "Recheck the plan" : "Watch",
      title: `${plural(offPlan.length, "SKU is", "SKUs are")} selling off the plan's split`,
      detail: `${names(offPlan.map((r) => ({ label: `${r.label} (${r.call.word.replace(/^Watch: /, "").toLowerCase()})` })))}. Last ${P.recent_window.days} days against the share the plan used.`,
      href: "#plan", scroll: "plan-sku-panel", go: "Open the production plan" });
  } else {
    items.push({ c: "green", word: "On plan", title: "Every SKU sells close to the plan's split", detail: `Last ${P.recent_window.days} days against the share the plan used.`, href: "#plan", scroll: "plan-sku-panel", go: "Open the production plan" });
  }
  // 5. Blinkit stock on hand and open POs, when the robot or an upload has brought them
  const D = await portalData();
  if (D && D.stock) {
    const low = D.stock.rows.filter((r) => ["red", "yellow"].includes(colourOf(r.status)));
    if (low.length) {
      const c = worst(low, (r) => r.status);
      items.push({ c, word: c === "red" ? "Runs out soon" : "Low", title: `${plural(low.length, "SKU is", "SKUs are")} low on Blinkit stock`,
        detail: `${names(low.map((r) => ({ label: `${r.label} (${r.days} days)` })))}. Stock on hand against the last ${D.stock.window.days} days' sales. Thresholds are proposals.`,
        href: "#fetch", scroll: "stock-panel", go: "See Blinkit stock" });
    } else {
      items.push({ c: "green", word: "Covered", title: "Blinkit stock covers a week or more for every SKU", detail: `From ${D.stock.file}.`,
        href: "#fetch", scroll: "stock-panel", go: "See Blinkit stock" });
    }
  }
  if (D && D.po) {
    const soon = D.po.open.filter((r) => ["red", "yellow"].includes(colourOf(r.status_light)));
    if (soon.length) {
      const c = worst(soon, (r) => r.status_light);
      items.push({ c, word: c === "red" ? "Expires soon" : "This week", title: `${plural(soon.length, "open PO expires", "open POs expire")} within a week`,
        detail: `${names(soon.map((r) => ({ label: `${r.po_number} (${r.status_light.why.replace(/\.$/, "").toLowerCase()})` })))}.`,
        href: "#fetch", scroll: "po-panel", go: "See open POs" });
    } else {
      items.push({ c: "green", word: "Time left", title: D.po.open.length ? "No open PO expires within a week" : "No open Blinkit POs",
        detail: `From ${D.po.file}.`, href: "#fetch", scroll: "po-panel", go: "See open POs" });
    }
  }
  // 6. Sheet check
  const c = ST.checks || {};
  if (c.differ > 0) {
    items.push({ c: "red", word: "Differ", title: `${plural(c.differ, "cell", "cells")} in your sheets ${c.differ === 1 ? "differs" : "differ"} from a fresh calculation`,
      detail: `Fix all makes corrected copies and leaves your files alone.${c.decisions ? ` ${plural(c.decisions, "question waits", "questions wait")} for your answer.` : ""}`,
      href: "#checks", scroll: "fix-panel", go: "Open the sheet check" });
  } else {
    items.push({ c: c.decisions ? "yellow" : "green", word: c.decisions ? "Your call" : "All match", title: "Every checked formula matches a fresh calculation",
      detail: c.decisions ? `${plural(c.decisions, "question waits", "questions wait")} for your answer.` : `${int(c.formula_checked)} formula cells checked.`, href: "#checks", scroll: "fix-panel", go: "Open the sheet check" });
  }

  items.sort((a, b) => SEV[a.c] - SEV[b.c]);
  const reds = items.filter((i) => i.c === "red").length, yellows = items.filter((i) => i.c === "yellow").length;
  $("#today-sub").textContent = reds || yellows
    ? `${reds ? plural(reds, "needs action", "need action") : ""}${reds && yellows ? ", " : ""}${yellows ? `${int(yellows)} to watch` : ""}. Red first.`
    : "Nothing needs action.";
  const arrow = `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg>`;
  $("#today-list").innerHTML = items.map((i) => `<li><a class="today-item" href="${i.href}" data-scroll="${i.scroll}">
      ${pill({ colour: i.c, word: i.word })}
      <span class="today-t"><b>${esc(i.title)}</b><span>${esc(i.detail)}</span></span>
      <span class="today-go">${esc(i.go)}${arrow}</span></a></li>`).join("");
}

/* ------------------------------------------------------------------ portal fetch */
function renderFetchBar() {
  const held = ST.held_back_days || [];
  $("#fetch-headline").textContent = `Sales in the app run to ${dLong(ST.data_through)}`;
  $("#fetch-sub").textContent = `${int(ST.rows)} Blinkit sale lines, ${int(ST.units)} units, from ${dLong(ST.data_from)}.` +
    (ST.batches.length ? ` ${ST.batches.length} file${ST.batches.length > 1 ? "s" : ""} received since the start.` : "");
}

async function showFetch() {
  renderFetchBar();
  renderBatches();
  if (cache.portals === null) {
    try { cache.portals = await api("/api/portals"); }
    catch (e) { cache.portals = e.status === 404 ? false : { error: e.message, portals: [] }; }
  }
  renderPortals();
  renderPortalData(await portalData());
  if ($("#setup").open) loadWhere();
  if (!$("#reset-box").childElementCount) resetIdle();
}

async function portalData() {
  if (cache.portalData === null) {
    try { cache.portalData = await api("/api/portal-data"); } catch (e) { cache.portalData = { stock: null, po: null }; }
  }
  return cache.portalData;
}

function renderPortalData(D) {
  const S = D && D.stock, O = D && D.po;
  $("#stock-panel").hidden = !S;
  if (S) {
    $("#stock-sub").textContent = `From ${S.file}, ${timeOf(S.when)}. Days of cover = stock on hand ÷ units a day, ${dShort(S.window.from)} to ${dShort(S.window.to)}. Thresholds are proposals.`;
    $("#stock-table").innerHTML = `<table><thead><tr><th>SKU</th><th class="n">Frontend</th><th class="n">Backend</th><th class="n">Total</th><th class="n">Facilities</th><th class="n">Units a day</th><th class="n">Days of cover</th><th>Status</th></tr></thead><tbody>
      ${S.rows.map((r) => `<tr><td class="name${stCell(r.status)}">${esc(r.label)}</td><td class="n">${int(r.frontend)}</td><td class="n">${int(r.backend)}</td><td class="n">${int(r.total)}</td>
        <td class="n">${int(r.facilities)}</td><td class="n">${r.per_day.toFixed(1)}</td><td class="n big-n">${r.days == null ? "" : r.days.toFixed(1)}</td><td>${pill(r.status, true)}</td></tr>`).join("")}
      </tbody></table>${S.not_in_file.length ? `<p class="note">Not in this file: ${esc(S.not_in_file.join(", "))}.</p>` : ""}`;
  }
  $("#po-panel").hidden = !O;
  if (O) {
    const st = Object.entries(O.statuses).map(([k, v]) => `${k} (${int(v)})`).join(", ");
    $("#po-sub").textContent = `From ${O.file}, ${timeOf(O.when)}. ${int(O.open.length)} open of ${int(O.total)}. Statuses in the file: ${st}.`;
    $("#po-table").innerHTML = O.open.length ? `<table><thead><tr><th>PO number</th><th>Facility</th><th>Status</th><th>Expiry date</th><th class="n">Qty</th><th class="n">Value</th><th>Status light</th></tr></thead><tbody>
      ${O.open.map((r) => `<tr><td class="name${stCell(r.status_light)}">${esc(r.po_number)}</td><td>${esc(r.facility)}</td><td>${esc(r.status)}</td><td>${esc(dShort(r.expiry_date))}</td>
        <td class="n">${int(r.qty)}</td><td class="n">${r.value == null ? "" : "₹" + int(r.value)}</td><td>${pill(r.status_light, true)}</td></tr>`).join("")}
      </tbody></table><p class="note">A PO counts as open unless its status says expired, cancelled, closed, completed, fulfilled, delivered, rejected or GRN. Tell us if a status word means something else.</p>`
      : `<p class="empty">No open POs in this file.</p>`;
  }
}

const REPORT_STATE = {
  ready: ["p-grn", "Fetched by the robot"],
  needs_sample: ["p-grey", "Needs one sample file"],
  totals_only: ["p-amb", "Totals only"],
};

function renderPortals() {
  const P = cache.portals;
  const note = $("#portal-note"), cards = $("#portal-cards"), btn = $("#fetch-now");
  note.classList.remove("info");
  if (P === false) {
    note.hidden = false;
    note.textContent = "The robot is being connected. Until then, drop a Blinkit sales export in the upload box below.";
    cards.innerHTML = ""; btn.disabled = true; return;
  }
  if (P.error) {
    note.hidden = false; note.textContent = "The portal list could not be loaded: " + P.error;
    cards.innerHTML = ""; btn.disabled = true; return;
  }
  note.hidden = !(P.schedule && P.schedule.text);
  note.classList.toggle("info", !note.hidden);
  if (!note.hidden) note.textContent = P.schedule.text;
  btn.disabled = fetchRunning || !!P.running;
  const routes = P.otp_routes || [];
  const otpPortals = (P.portals || []).filter((p) => /otp/i.test(p.login || "") && routes.length);
  const inboxWarn = (p) => (p.otp_route === "inbox" && p.inbox_ready === false ? `<span class="why warn">The robot's inbox is not set up yet. Use the code box for now.</span>` : "");
  $("#portal-settings").innerHTML = otpPortals.length ? otpPortals.map((p) => `<div class="setting-row" data-portal="${esc(p.slug)}">
      <div class="setting-name"><b>${esc(p.name)}</b>${p.mock ? ` <span class="tag tag-mock">MOCK</span>` : p.real ? ` <span class="tag tag-real">REAL</span>` : ""}</div>
      <div class="setting-ctl">
        <label class="field"><span>Login code comes from</span>
          <select class="input" id="route-${esc(p.slug)}" data-route-for="${esc(p.slug)}">
            ${routes.map((r) => `<option value="${esc(r.id)}"${r.id === p.otp_route ? " selected" : ""}>${esc(r.label)}</option>`).join("")}
          </select></label>
        <span class="why">${esc((routes.find((r) => r.id === p.otp_route) || {}).detail || "")}</span>${inboxWarn(p)}
        <label class="tick"><input type="checkbox" data-saved-for="${esc(p.slug)}"${p.use_saved_login ? " checked" : ""}> Reuse the saved login when it still works</label>
      </div></div>`).join("") : `<p class="note">No portal here needs a login code.</p>`;
  cards.innerHTML = (P.portals || []).map((p) => {
    const hasOtp = /otp/i.test(p.login || "");
    const routeSel = hasOtp && routes.length ? `
      <dt>Login code</dt>
      <dd>${esc((routes.find((r) => r.id === p.otp_route) || {}).label || p.otp_route || "")}${inboxWarn(p)}
        <button type="button" class="link-btn" data-open-setup>Change</button></dd>` : "";
    const lr = p.last_run;
    const last = lr
      ? `<b>${lr.ok ? "Last run worked" : "Last run failed"}</b>, ${esc(timeOf(lr.when))}. ${esc(lr.msg || (lr.rows_added != null ? `${int(lr.rows_added)} rows added.` : ""))}${lr.otp ? ` Code: ${esc(lr.otp)}.` : ""}`
      : "Not run yet.";
    const waiting = p.waiting && (p.waiting.text || (p.waiting.days || []).length)
      ? `<dt>Waiting</dt><dd>${esc(p.waiting.text || rangeText(p.waiting.days))}</dd>` : "";
    return `<article class="card" data-portal="${esc(p.slug)}">
      <div class="card-head"><h2>${esc(p.name)}</h2>${p.mock ? `<span class="tag tag-mock" title="A stand-in built for this demo. It is not the real portal.">MOCK</span>` : p.real ? `<span class="tag tag-real" title="The real Blinkit portal, partnersbiz.com">REAL</span>` : ""}
        ${p.url ? `<a class="tag tag-soft" href="${esc(p.url)}" target="_blank" rel="noopener">Open the mock portal</a>` : ""}</div>
      <dl><dt>Login</dt><dd>${esc(p.login || "")}</dd>${routeSel}${waiting}</dl>
      ${(p.missing || []).length ? `<p class="warn-line">Settings still missing for the real portal: ${esc(p.missing.join(", "))}. Fetch now stops at the start until they are set.</p>` : ""}
      <ul class="reports">${(p.reports || []).map((r) => {
        const [cls, word] = REPORT_STATE[r.state] || ["p-grey", r.state];
        return `<li class="${r.state === "needs_sample" ? "off" : ""}"><span>${esc(r.name)}</span><span class="pill ${cls}">${esc(word)}</span>${r.note ? `<small>${esc(r.note)}</small>` : ""}</li>`;
      }).join("")}</ul>
      <div class="card-foot">${last}</div>
    </article>`;
  }).join("");
}
const timeOf = (iso) => { if (!iso) return ""; const t = String(iso).slice(11, 16); return `${dShort(iso)}${t ? " at " + t : ""}`; };
function rangeText(days) {
  if (!days || !days.length) return "";
  const s = [...days].sort();
  if (s.length === 1) return dShort(s[0]);
  const [y1, m1] = parts(s[0]), [y2, m2, d2] = parts(s[s.length - 1]);
  return (y1 === y2 && m1 === m2) ? `${parts(s[0])[2]} to ${d2} ${MON[m2 - 1]}` : `${dShort(s[0])} to ${dShort(s[s.length - 1])}`;
}

function renderBatches() {
  const b = ST.batches || [];
  $("#batches-sub").textContent = b.length ? "Newest first. Every file is checked before it counts." : "";
  $("#batches").innerHTML = b.length ? b.map((x) => `
    <div class="batch">
      <div class="batch-head"><b>${esc(x.file)}</b><span class="tag tag-soft">${esc(x.source)}</span>
        <span class="muted">${esc(timeOf(x.when))}</span></div>
      <div class="batch-head" style="margin-top:4px"><span><b>${int(x.rows_added)}</b> ${x.kind ? "rows read" : "rows added"}</span>
        <span class="muted">${int(x.rows_skipped)} skipped as already held</span>
        ${x.from ? `<span class="muted">${esc(dShort(x.from))} to ${esc(dShort(x.to))}</span>` : `<span class="muted">${x.kind === "stock" ? "Stock on Hand" : x.kind === "po" ? "PO file" : ""}</span>`}
        ${x.units_added ? `<span class="muted">${int(x.units_added)} units</span>` : ""}</div>
      <ul>${(x.checks || []).map((c) => `<li class="${c.ok ? "" : "no"}"><b>${esc(c.check)}</b>: ${esc(c.detail)}</li>`).join("")}</ul>
    </div>`).join("") : `<p class="empty">Nothing received yet. Press Fetch now, or upload a file.</p>`;
}

function resetIdle() {
  $("#reset-box").innerHTML = `<button class="btn ghost" type="button" data-reset="ask">Reset to starting data</button>`;
}
function resetAsk() {
  $("#reset-box").innerHTML = `<p class="warn-line"><b>Reset the sales data?</b> Every row fetched or uploaded since the start is removed.
    The robot can fetch its rows again. An uploaded file would need uploading again.</p>
    <div class="row-btns"><button class="btn danger" type="button" data-reset="yes">Yes, reset</button>
    <button class="btn ghost" type="button" data-reset="cancel">Cancel</button></div>`;
  $("[data-reset=cancel]").focus();
}

function banner(html, bad = false) {
  const b = $("#fetch-banner"); b.hidden = false; b.className = "banner" + (bad ? " bad" : ""); b.innerHTML = html;
}
function newDataMessage(rows, days) {
  if (!rows) return "Nothing new. Every row in the file is already in the app.";
  const n = (days || []).length;
  const d = n ? `${n} new day${n > 1 ? "s" : ""} added: ${rangeText(days)}. ` : `${int(rows)} rows added. `;
  return `${d}<span>Tracker, plan and calculator updated.</span>`;
}
async function afterNewData(rows, days) {
  invalidate();
  await loadState();
  banner(newDataMessage(rows, days));
  if (current() === "fetch") await showFetch(); else show(current());
}

function startFetch() {
  const P = cache.portals;
  if (!P || !P.portals || fetchRunning) return;
  fetchRunning = true;
  $("#fetch-now").disabled = true; $("#fetch-now").textContent = "Fetching…";
  $("#fetch-banner").hidden = true;
  const panel = $("#fetch-log-panel"), log = $("#fetch-log");
  panel.hidden = false; log.innerHTML = ""; $("#fetch-log-sub").textContent = "Live.";
  panel.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
  $("#robot-screen").hidden = true;
  const names = Object.fromEntries(P.portals.map((p) => [p.slug, p.name]));
  const isMock = Object.fromEntries(P.portals.map((p) => [p.slug, !!p.mock]));
  const slugs = P.portals.map((p) => p.slug).join(",");
  const es = new EventSource("/api/fetch?portals=" + encodeURIComponent(slugs));
  let finished = false;
  const groupFor = (slug) => {
    const id = "log-" + (slug || "all");
    let g = document.getElementById(id);
    if (!g) {
      g = document.createElement("div"); g.className = "log-portal"; g.id = id;
      g.innerHTML = `<h3>${esc(names[slug] || "Robot")}${slug ? (isMock[slug] ? ` <span class="tag tag-mock">MOCK</span>` : ` <span class="tag tag-real">REAL</span>`) : ""}</h3><ol></ol>`;
      log.appendChild(g);
    }
    return $("ol", g);
  };
  const done = (ok, text) => {
    finished = true; es.close(); fetchRunning = false;
    $("#fetch-now").textContent = "Fetch now"; $("#fetch-now").disabled = false;
    $("#fetch-log-sub").textContent = text;
  };
  es.onmessage = async (m) => {
    let ev; try { ev = JSON.parse(m.data); } catch (e) { return; }
    if (ev.step === "finished") {
      done(ev.ok, ev.ok ? "Finished." : "Finished with a problem.");
      invalidate(); await loadState(); cache.portals = null;
      if (ev.ok === false && !ev.rows_added) banner(esc(ev.msg || "The fetch did not finish. See the steps below."), true);
      else banner(newDataMessage(ev.rows_added, ev.new_days));
      if (current() === "fetch") await showFetch();
      return;
    }
    const ol = groupFor(ev.portal);
    if (ev.step === "shot") {
      showScreen(ev.img, ev.msg);
      const li = document.createElement("li"); li.className = "s-shot";
      li.innerHTML = `<button type="button" class="shot-thumb" title="Show this screen"><img src="${esc(ev.img)}" alt=""></button><span>${esc(ev.msg)}</span>`;
      $("button", li).addEventListener("click", () => showScreen(ev.img, ev.msg));
      ol.appendChild(li); return;
    }
    if (ev.step === "mail") {
      const li = document.createElement("li"); li.className = "s-mail";
      li.innerHTML = `<span>${esc(ev.msg)}</span><div class="mail-card">
        <div><span>From</span>${esc(ev.sender || "")}</div>
        <div><span>Subject</span>${esc(ev.subject || "")}</div>
        <div><span>Arrived</span>${esc(ev.received || "")}${ev.forwarded ? " (forwarded)" : ""}</div>
        <div><span>Code</span><b class="mail-code">${esc(ev.code || "")}</b></div></div>`;
      ol.appendChild(li); return;
    }
    const li = document.createElement("li");
    const now = new Date().toTimeString().slice(0, 8);
    const isOtp = ["otp_wait", "need_code", "otp_read"].includes(ev.step);
    li.className = `s-${ev.step}` + (isOtp ? " otp" : "") + (ev.step === "check" ? (ev.ok === false ? " bad" : " ok") : "");
    li.innerHTML = `<time>${now}</time>${esc(ev.msg || ev.step)}`;
    if (ev.step === "need_code") {
      const f = document.createElement("form"); f.className = "code-form";
      f.innerHTML = `<label class="sr-only" for="code-${esc(ev.portal)}">Login code for ${esc(names[ev.portal] || ev.portal)}</label>
        <input class="input" id="code-${esc(ev.portal)}" inputmode="numeric" autocomplete="one-time-code" maxlength="8" placeholder="Code" required>
        <button class="btn small leaf" type="submit">Send code</button>`;
      f.addEventListener("submit", async (e) => {
        e.preventDefault();
        const code = $("input", f).value.trim(); if (!code) return;
        try { await post("/api/otp", { portal: ev.portal, code }); $("button", f).disabled = true; $("input", f).disabled = true; }
        catch (err) { toast("The code could not be sent: " + err.message, true); }
      });
      li.appendChild(f);
      if (ev.hint) {
        const h = document.createElement("span"); h.className = "why";
        h.textContent = `MOCK portal code: ${ev.hint}. On a real portal this arrives by email.`;
        li.appendChild(h);
      }
      setTimeout(() => $("input", f).focus(), 30);
    }
    ol.appendChild(li);
  };
  es.onerror = () => {
    if (finished) return;
    done(false, "The connection to the robot dropped.");
    banner("The fetch stopped before it finished. <span>Nothing was added unless a step above says so. Try again, or upload the file.</span>", true);
    cache.portals = null; loadState().then(() => current() === "fetch" && showFetch());
  };
}

function fixBox(f) {
  return `<div class="fix-box"><h4>How to fix it</h4><p class="why">${esc(f.time || "")}</p>
    ${(f.formulas || []).map((x) => `<div class="fix-formula"><div class="fix-cell">${esc(x.cell)}, ${esc(x.what)}</div>
      <code>${esc(x.text)}</code><button type="button" class="btn small" data-copy="${esc(x.text)}">Copy</button></div>`).join("")}
    <ol>${(f.steps || []).map((t) => `<li>${esc(t)}</li>`).join("")}</ol></div>`;
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-copy]"); if (!b) return;
  try { await navigator.clipboard.writeText(b.dataset.copy); b.textContent = "Copied"; setTimeout(() => (b.textContent = "Copy"), 1500); }
  catch (err) { toast("Copy did not work. Select the formula and copy it by hand.", true); }
});

function showScreen(src, cap) {
  const f = $("#robot-screen"); f.hidden = false;
  let img = $("#robot-screen-img");
  if (!img) {
    img = document.createElement("img"); img.id = "robot-screen-img";
    $("#robot-screen-cap").before(img);
  }
  img.src = src; img.alt = cap || "";
  $("#robot-screen-cap").textContent = cap || "";
}

async function loadWhere() {
  const box = $("#where");
  let W;
  try { W = await api("/api/where"); } catch (e) { box.innerHTML = `<p class="note">Could not read where the app runs: ${esc(e.message)}</p>`; return; }
  const flow = [
    ["live", "Blinkit portal", "MOCK for now. The real one after your written OK."],
    ["live", "Robot", "A real Chrome browser in AWS. Logs in, reads the OTP mail, downloads the report."],
    ["live", "File checks", "Columns, dates, product codes, quantity × MRP = GMV, nothing counted twice."],
    ["live", "Private S3 bucket", "Your workbooks and every file the robot fetched. Encrypted."],
    ["live", "This app", "Tracker, plan and calculator, worked out again from the new rows."],
  ];
  const next = [
    ["Daily 07:00 run", "EventBridge starts the robot each morning. No one presses Fetch now."],
    ["Runs only when needed", "The robot wakes, fetches and stops. This is what keeps AWS at about ₹800 a month."],
    ["Your own AWS account", "Moved into an account in Lickles' name, in Mumbai."],
  ];
  const step = (k, t, d) => `<div class="flow-step ${k}"><b>${esc(t)}</b><span>${esc(d)}</span></div>`;
  let facts = "";
  if (W.on_aws) {
    const T = W.task || {}, B = W.bucket || {};
    const counts = B.counts || {};
    const since = T.started ? new Date(T.started).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
    facts = `<dl class="facts">
      <div><dt>Region</dt><dd>AWS Mumbai (${esc(W.region || "ap-south-1")})${T.zone ? `, zone ${esc(T.zone)}` : ""}. The data stays in India.</dd></div>
      <div><dt>Running on</dt><dd>${esc(T.launch === "FARGATE" || !T.launch ? "AWS Fargate (ECS)" : T.launch)}${T.cpu ? `, ${esc(String(T.cpu))} vCPU` : ""}${T.memory_mb ? `, ${int(T.memory_mb / 1024)} GB` : ""}${since ? `. Up since ${esc(since)}` : ""}.</dd></div>
      <div><dt>Files kept</dt><dd>Private S3 bucket, encrypted, HTTPS only: ${int(counts.real || 0)} workbooks, ${int(counts.downloads || 0)} fetched files, ${counts.sessions ? "1 saved portal login" : "no saved login"}.</dd></div>
      <div><dt>Passwords</dt><dd>AWS Parameter Store, encrypted. Stored: ${(W.settings || []).map((n) => `<code>${esc(n)}</code>`).join(" ") || "none"}. Values are never shown or kept in code.</dd></div>
      <div><dt>OTP inbox</dt><dd>${W.inbox_ready ? "Connected. The robot reads the code mail itself." : "Not connected. The code is typed on this page."}</dd></div>
    </dl>
    ${(B.latest || []).length ? `<h3 class="mini-h">Latest files the robot saved to the bucket</h3><ul class="file-list">${B.latest.map((f) => `<li><code>${esc(f.name)}</code><span>${esc(f.when)}, ${esc(String(f.kb))} KB</span></li>`).join("")}</ul>` : ""}`;
  } else {
    facts = `<p class="note">Running on this laptop. On AWS this panel shows the live service, the bucket and the stored settings.</p>`;
  }
  box.innerHTML = `<div class="flow">${flow.map((f) => step(...f)).join('<span class="flow-arrow" aria-hidden="true">→</span>')}</div>
    <h3 class="mini-h">Next steps</h3><div class="flow next">${next.map(([t, d]) => step("next", t, d)).join("")}</div>
    ${facts}`;
}

async function uploadFile(file) {
  const out = $("#upload-out");
  if (!file) return;
  out.innerHTML = `<span class="muted">Checking ${esc(file.name)}…</span>`;
  try {
    const r = await fetch("/api/upload?name=" + encodeURIComponent(file.name), { method: "POST", body: file });
    const j = await r.json();
    if (!r.ok) { out.innerHTML = `<p class="bad">${esc(j.detail || "The file could not be read.")}</p>`; return; }
    if (!j.ok) { out.innerHTML = `<p class="bad">File rejected. ${esc(j.rejected)}</p><p class="muted">Nothing was added.</p>`; return; }
    const b = j.batch;
    if (b.kind) {
      const what = b.kind === "stock" ? "Stock on Hand" : "PO file";
      out.innerHTML = `<p class="good">${esc(b.file)} read as a ${what}. ${int(b.rows_added)} rows.</p>`;
      invalidate(); await loadState(); await showFetch();
      document.getElementById(b.kind === "stock" ? "stock-panel" : "po-panel").scrollIntoView({ block: "start" });
    } else {
      out.innerHTML = `<p class="good">${esc(b.file)} passed its checks. ${int(b.rows_added)} rows added, ${int(b.rows_skipped)} skipped as already held.</p>`;
      await afterNewData(b.rows_added, b.new_days);
    }
  } catch (e) { out.innerHTML = `<p class="bad">Upload failed: ${esc(e.message)}</p>`; }
  $("#file-input").value = "";
}

/* ------------------------------------------------------------------ tracker */
async function showTracker() {
  const sel = $("#tracker-month");
  const months = ST.months || [];
  if (!trackIn.year || !months.some((m) => m.year === trackIn.year && m.month === trackIn.month)) {
    const last = months[months.length - 1]; if (last) { trackIn.year = last.year; trackIn.month = last.month; }
  }
  sel.innerHTML = months.map((m) => `<option value="${m.year}-${m.month}"${m.year === trackIn.year && m.month === trackIn.month ? " selected" : ""}>${esc(m.name)}</option>`).join("");
  const key = `${trackIn.year}-${trackIn.month}`;
  if (!cache.tracker[key]) {
    $("#tracker-grid").innerHTML = `<p class="loading">Loading…</p>`;
    cache.tracker[key] = await api(`/api/tracker?year=${trackIn.year}&month=${trackIn.month}`);
  }
  renderTracker(cache.tracker[key]);
}

function renderTracker(T) {
  const rev = trackIn.measure === "revenue";
  const f = rev ? rs : int;
  const field = rev ? "revenue" : "units";
  $$("#view-tracker .seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.measure === trackIn.measure)));
  $("#tracker-sub").textContent = `${T.platform}, ${T.month_name}. Sales in the app run to ${dLong(T.data_through)}.`;
  const c = ST.checks || {};
  $("#tracker-checked").innerHTML = c.differ > 0
    ? `<a class="pill p-red" href="#checks" title="Open the sheet check">Your sheet differs in ${int(c.differ)} cells</a>`
    : `<a class="pill p-grn" href="#checks">Checked against your sheet</a>`;
  const days = [...Array(T.days).keys()].map((i) => i + 1);
  const has = (d) => T.last_day != null && d <= T.last_day && d >= (T.first_day || 1);
  const max = Math.max(1, ...T.rows.flatMap((r) => r[field]));
  const wd = (d) => new Date(T.year, T.month - 1, d).getDay();
  const head = `<tr><th class="c-name">SKU</th>${days.map((d) => `<th class="${wd(d) === 0 || wd(d) === 6 ? "wk" : ""}" title="${d} ${MON[T.month - 1]} ${T.year}, ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][wd(d)]}">${d}</th>`).join("")}
    <th class="c-total n">Total</th><th class="c-trend">Last 7 days</th></tr>`;
  const body = T.rows.map((r) => {
    const t = r.trend || {};
    const ch = t.change == null ? "" : `<span class="${t.change < 0 ? "down" : "up"}">${t.change > 0 ? "+" : ""}${(t.change * 100).toFixed(0)}%</span> `;
    return `<tr><td class="c-name name${stCell(t.status)}">${esc(r.label)}<small>${esc(r.short)}</small></td>
      ${days.map((d) => {
        if (!has(d)) return `<td class="d empty" aria-label="no data"></td>`;
        const v = r[field][d - 1];
        const a = v > 0 ? (0.05 + 0.25 * (v / max)).toFixed(3) : 0;
        return `<td class="d${v ? "" : " zero"}"${v ? ` style="background:rgba(47,125,91,${a})"` : ""}>${v ? f(v) : "0"}</td>`;
      }).join("")}
      <td class="c-total n">${f(rev ? r.total_revenue : r.total_units)}</td>
      <td class="c-trend">${pill(t.status)}<span class="why">${ch}${int(t.recent)} units, was ${int(t.before)}</span></td></tr>`;
  }).join("");
  const tot = rev ? T.day_revenue : T.day_units;
  const foot = `<tr class="total"><td class="c-name">All SKUs</td>${days.map((d) => (has(d) ? `<td class="d">${f(tot[d - 1])}</td>` : `<td class="d empty"></td>`)).join("")}
    <td class="c-total n">${f(rev ? T.total_revenue : T.total_units)}</td><td class="c-trend"></td></tr>`;
  $("#tracker-grid").innerHTML = `<table class="grid-t${rev ? " rev" : ""}"><thead>${head}</thead><tbody>${body}${foot}</tbody></table>`;
  const w = T.trend_window || {};
  $("#tracker-note").textContent = `${T.revenue_rule} The trend compares ${dShort(w.recent_from)} to ${dShort(w.recent_to)} with ${dShort(w.before_from)} to ${dShort(w.before_to)}.` +
    (T.last_day != null && T.last_day < T.days ? ` Days after ${T.last_day} ${MON[T.month - 1]} are empty because no sales file covers them yet.` : "");
  const o = T.other_platforms || {};
  const small = (title, p) => !p ? "" : `<div class="panel"><div class="panel-head"><h2>${esc(title)}</h2><span class="pill p-grey">Not checked</span><span class="sub">${esc(p.month || "")}</span></div>
    <div class="scroll"><table><thead><tr><th>Product</th><th class="n">Units</th><th class="n">Revenue</th></tr></thead><tbody>
    ${(p.rows || []).map((r) => `<tr><td class="name">${esc(r.name)}<small>${esc(r.code)}</small></td><td class="n">${int(r.units)}</td><td class="n">${rs(r.revenue)}</td></tr>`).join("")}
    <tr class="total"><td>Total</td><td class="n">${int((p.rows || []).reduce((a, r) => a + r.units, 0))}</td><td class="n">${rs((p.rows || []).reduce((a, r) => a + r.revenue, 0))}</td></tr>
    </tbody></table></div><p class="note">${esc(p.note || "")} Shown as typed in your sheet. It cannot be checked until one raw export arrives.</p></div>`;
  $("#tracker-others").innerHTML = small("Flipkart Minutes", o.flipkart_minutes) + small("BigBasket", o.bigbasket);
}

/* ------------------------------------------------------------------ plan */
let planSeq = 0;
async function showPlan() {
  const t = $("#plan-target"), c = $("#plan-case"), d = $("#plan-through");
  if (document.activeElement !== t) t.value = planIn.target;
  if (document.activeElement !== c) c.value = planIn.case_size;
  d.min = ST.data_from; d.max = ST.data_through;
  if (document.activeElement !== d) d.value = planIn.through || ST.data_through;
  await Promise.all([loadPlan(), showSurge()]);
}
function planQuery() {
  const q = new URLSearchParams();
  if (planIn.target) q.set("target", planIn.target);
  if (planIn.case_size) q.set("case_size", planIn.case_size);
  if (planIn.through) q.set("through", planIn.through);
  return q;
}
async function loadPlan() {
  const seq = ++planSeq;
  let P;
  try { P = await api("/api/plan?" + planQuery()); }
  catch (e) { if (seq === planSeq) $("#plan-same").innerHTML = `<span class="err">${esc(e.message)}</span>`; return; }
  if (seq === planSeq) renderPlan(P);
}

function renderPlan(P) {
  $("#plan-tiles").innerHTML = [
    ["Target", int(P.target), "packets over January and February"],
    ["Cases per month", int(P.cases_per_month), `${int(P.case_size)} packets a case`],
    ["Packets planned", int(P.packets), `${int(P.jan)} each month`],
    ["Leftover cases", int(P.extra_cases), "given one each to the largest fractions"],
    ["Sales used", int(P.total_units), `units, ${dShort(P.data_from)} to ${dShort(P.through)}`],
  ].map(([k, v, s]) => `<div class="tile"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div><div class="s">${esc(s)}</div></div>`).join("");

  const why = [];
  if (P.target !== P.sheet.target) why.push(`the target is ${int(P.target)}, your sheet has ${int(P.sheet.target)}`);
  if (P.case_size !== P.sheet.case_size) why.push(`the case size is ${int(P.case_size)}, your sheet has ${int(P.sheet.case_size)}`);
  if (P.through !== P.sheet.through) why.push(`sales run to ${dShort(P.through)}, your sheet stops at ${dShort(P.sheet.through)}`);
  const same = P.same_as_sheet && P.case_size === P.sheet.case_size;
  $("#plan-same").innerHTML = same
    ? `<span class="pill p-grn">Same as your sheet</span><span class="muted">Every SKU matches Production F7:F14 (${int(P.sheet.packets)} packets, sales to ${esc(dShort(P.sheet.through))}).</span>`
    : `<span class="pill p-amb">Differs from your sheet</span><span class="muted">${why.length ? "Because " + esc(why.join(", and ")) + "." : "The split has moved."}</span>`;
  const K0 = P.packaging;
  const shortP = K0.rows.filter((r) => r.status && r.status.colour === "red"), tightP = K0.rows.filter((r) => r.status && r.status.colour === "yellow");
  const offP = P.rows.filter((r) => r.call && ["red", "yellow"].includes(r.call.colour));
  const lines = [];
  if (shortP.length) lines.push(`<p>${pill(shortP[0].status)}<span><b>${esc(names(shortP))}</b> ${shortP.length === 1 ? "does" : "do"} not have enough pouches in the packaging order.${tightP.length ? ` ${int(tightP.length)} more ${tightP.length === 1 ? "is" : "are"} tight.` : ""} <a href="#plan" data-scroll="pack-panel">See the pouches</a></span></p>`);
  if (offP.length) lines.push(`<p>${pill({ colour: offP.some((r) => r.call.colour === "red") ? "red" : "yellow", word: offP.some((r) => r.call.colour === "red") ? "Recheck the plan" : "Watch" })}<span><b>${esc(names(offP))}</b> ${offP.length === 1 ? "is" : "are"} selling off the plan's split. <a href="#plan" data-scroll="plan-sku-panel">See the SKUs</a></span></p>`);
  $("#plan-alert").hidden = !lines.length;
  $("#plan-alert").innerHTML = lines.join("");
  $("#plan-sub").textContent = `Production call compares the plan's share with the last ${P.recent_window.days} days (${dShort(P.recent_window.from)} to ${dShort(P.recent_window.to)}).`;

  $("#plan-table").innerHTML = `<table><thead><tr><th>SKU</th><th class="n">Units sold</th><th class="n">Sales share</th><th class="n">Cases a month</th>
    <th class="n">January</th><th class="n">February</th><th class="n">Total packets</th><th class="n">Against your sheet</th><th>Production call</th></tr></thead><tbody>
    ${P.rows.map((r) => `<tr><td class="name${stCell(r.call)}">${esc(r.label)}<small>${esc(r.name)}</small></td>
      <td class="n">${int(r.units)}</td><td class="n">${pct(r.share)}</td>
      <td class="n" title="Exact share of cases: ${NF2.format(r.exact_cases)}">${int(r.final_cases)}${r.final_cases > r.full_cases ? ` <span class="muted" title="Rounded up: got one of the leftover cases">▲</span>` : ""}</td>
      <td class="n">${int(r.jan)}</td><td class="n">${int(r.feb)}</td><td class="n big-n">${int(r.packets)}</td>
      <td class="n">${r.change_vs_sheet === 0 ? `<span class="zero">same</span>` : `<span class="${r.change_vs_sheet > 0 ? "up" : "down"}">${signed(r.change_vs_sheet)}</span>`}</td>
      <td>${pill(r.call, true)}</td></tr>`).join("")}
    <tr class="total"><td>Total</td><td class="n">${int(P.total_units)}</td><td class="n">100.0%</td><td class="n">${int(P.cases_per_month)}</td>
      <td class="n">${int(P.jan)}</td><td class="n">${int(P.feb)}</td><td class="n">${int(P.packets)}</td><td class="n">${P.packets - P.sheet.packets === 0 ? "" : signed(P.packets - P.sheet.packets)}</td><td></td></tr>
    </tbody></table>`;

  const L = P.ingredients.lines, F = P.ingredients.finished;
  $("#plan-materials").innerHTML = `<table><thead><tr><th>Material</th><th class="n">January kg</th><th class="n">February kg</th><th class="n">Total kg</th><th class="n">With ${pct(P.loss, 0)} loss</th></tr></thead><tbody>
    ${L.map((l) => `<tr><td class="name">${esc(l.material)}</td><td class="n">${kg(l.jan)}</td><td class="n">${kg(l.feb)}</td><td class="n big-n">${kg(l.total)}</td>
      <td class="n">${l.loss_applies ? `<span class="pill p-amb" title="Open question">${kg(l.with_loss)}</span>` : `<span class="zero">same</span>`}</td></tr>`).join("")}
    <tr class="total"><td>${esc(F.material)}</td><td class="n">${kg(F.jan)}</td><td class="n">${kg(F.feb)}</td><td class="n">${kg(F.total)}</td><td class="n"></td></tr></tbody></table>`;
  const gap = L.filter((l) => l.loss_applies).reduce((a, l) => a + (l.with_loss - l.total), 0);
  $("#plan-loss-note").innerHTML = `<b>Open question for you.</b> Your Requirements tab lists base as finished weight. Your Calculator adds ${pct(P.loss, 0)} for moisture loss. The two are ${kg(gap)} kg apart on base for these packets. Both figures are shown until you decide which one to buy against.`;

  const K = P.packaging;
  $("#plan-pack-sub").textContent = `${int(K.pouches_per_kg)} pouches a kg, PI kg from your PI YEILD tab.`;
  $("#plan-pack").innerHTML = `<table><thead><tr><th>SKU</th><th class="n">Pouches needed</th><th class="n">PI kg</th><th class="n">PI pouches</th><th class="n">Spare or short</th><th>Status</th></tr></thead><tbody>
    ${K.rows.map((r) => `<tr><td class="name${stCell(r.status)}">${esc(r.label)}</td><td class="n">${int(r.units)}</td><td class="n">${kg(r.pi_kg)}</td><td class="n">${int(r.pi_pouches)}</td>
      <td class="n"><span class="${r.surplus < 0 ? "down" : "up"}">${signed(r.surplus)}</span></td><td>${pill(r.status, true)}</td></tr>`).join("")}
    <tr class="total"><td>Total</td><td class="n">${int(K.units)}</td><td class="n">${kg(K.pi_kg)}</td><td class="n">${int(K.pi_pouches)}</td><td class="n">${signed(K.surplus)}</td><td></td></tr></tbody></table>
    <p class="note">Spare pouches across SKUs: ${int(K.surplus_only)}. Short across SKUs: ${int(K.shortfall_only)}. Spare pouches of one design cannot cover another.</p>`;
}

/* ------------------------------------------------------------------ Shark Tank surge (on the Plan tab) */
const surgeIn = { air: localStorage.getItem("lickles.surge.air") || "", multiple: null, days: null };
let surgeSeq = 0;
function showSurge() {
  const a = $("#surge-air"), m = $("#surge-multiple"), d = $("#surge-days");
  const th = ST.thresholds;
  a.min = new Date().toISOString().slice(0, 10);
  if (document.activeElement !== a) a.value = surgeIn.air;
  if (document.activeElement !== m) m.value = surgeIn.multiple ?? th.surge_multiple;
  if (document.activeElement !== d) d.value = surgeIn.days ?? th.surge_days;
  return loadSurge();
}
async function loadSurge() {
  const out = $("#surge-out");
  if (!surgeIn.air) { out.innerHTML = `<p class="note">Type the air date to see what the episode needs.</p>`; return; }
  const q = new URLSearchParams({ air: surgeIn.air });
  if (surgeIn.multiple) q.set("multiple", surgeIn.multiple);
  if (surgeIn.days) q.set("days", surgeIn.days);
  const seq = ++surgeSeq;
  let G;
  try { G = await api("/api/surge?" + q); }
  catch (e) { if (seq === surgeSeq) out.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
  if (seq === surgeSeq) renderSurge(G);
}
function renderSurge(G) {
  const t = G.totals, D = G.dates, I = G.inputs;
  const sendTile = G.stock_file
    ? ["Packets to send to Blinkit", t.send == null ? "" : int(t.send), `by ${dLong(D.stock_by)}, from the Stock on Hand file of ${dShort(G.stock_file.when)}`]
    : ["Packets to send to Blinkit", "No stock file", "fetch Stock on Hand on Portal fetch"];
  const reds = G.rows.filter((r) => r.status.colour === "red").length;
  $("#surge-out").innerHTML = `
    <div class="tiles">${[
      ["Days to the episode", int(D.days_to_air), `airs ${dLong(D.air)}`],
      ["Stock at Blinkit by", dLong(D.stock_by), `${int(I.stock_by_days)} days before airing, ${int(D.days_to_stock_by)} days from today`],
      ["Extra packets to make", int(t.extra_packets), `${int(t.extra_cases)} cases on top of the plan's ${int(G.plan_packets)}, in ${G.month_name}`],
      sendTile,
    ].map(([k, v, s]) => `<div class="tile"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div><div class="s">${esc(s)}</div></div>`).join("")}</div>
    ${!G.in_plan_months ? `<p class="note"><b>The air date is outside January and February.</b> The plan covers those two months, so the extra packets are counted in January.</p>` : ""}
    ${G.data_age_days > 3 ? `<p class="note">Normal sales are the last ${int(G.window.days)} days of Blinkit sales in the app (${dShort(G.window.from)} to ${dShort(G.window.to)}). That is ${int(G.data_age_days)} days old: press Fetch now for newer days.</p>` : ""}
    ${reds ? `<div class="alert-lines"><p>${pill({ colour: "red", word: "Runs out on day one" })}<span><b>${esc(names(G.rows.filter((r) => r.status.colour === "red")))}</b> would run out on the first surge day with the stock Blinkit holds now.</span></p></div>` : ""}
    <h3 class="sub-h">Packets by SKU</h3>
    <div class="scroll"><table><thead><tr><th>SKU</th><th class="n">Units a day now</th><th class="n">Sold over ${int(I.surge_days)} surge days</th>
      <th class="n">Extra to make</th><th class="n">Blinkit stock now</th><th class="n">Left by the air date</th><th class="n">To send</th><th>Blinkit stock</th></tr></thead><tbody>
      ${G.rows.map((r) => `<tr><td class="name${stCell(r.status)}">${esc(r.label)}<small>${esc(r.name)}</small></td>
        <td class="n">${NF1.format(r.per_day)}</td><td class="n">${int(r.surge_demand)}</td>
        <td class="n big-n" title="${NF1.format(r.extra_exact)} packets, rounded up to ${int(r.extra_cases)} cases of ${int(I.case_size)}">${int(r.extra_packets)}</td>
        <td class="n">${r.on_hand == null ? "" : int(r.on_hand)}</td><td class="n">${r.at_air == null ? "" : int(r.at_air)}</td>
        <td class="n">${r.send == null ? "" : int(r.send)}</td><td>${pill(r.status, !!G.stock_file)}</td></tr>`).join("")}
      <tr class="total"><td>Total</td><td class="n">${NF1.format(t.per_day)}</td><td class="n">${int(t.surge_demand)}</td><td class="n">${int(t.extra_packets)}</td>
        <td class="n">${t.on_hand == null ? "" : int(t.on_hand)}</td><td class="n">${t.at_air == null ? "" : int(t.at_air)}</td><td class="n">${t.send == null ? "" : int(t.send)}</td><td></td></tr>
    </tbody></table></div>
    <h3 class="sub-h">Materials for the extra packets</h3>
    ${G.materials.length ? `<div class="scroll"><table><thead><tr><th>Material</th><th class="n">Extra kg needed</th><th class="n">Stock kg</th><th class="n">Order kg, plan only</th><th class="n">Order kg, with the surge</th><th>Status with the surge</th></tr></thead><tbody>
      ${G.materials.map((m) => `<tr><td class="name${stCell(m.status)}">${esc(m.label)}<small>${esc(SURGE_GROUP[m.group] || "")}</small></td>
        <td class="n">${kg(m.extra_need)}</td><td class="n">${m.stock == null ? `<span class="zero">none in sheet</span>` : kg(m.stock)}</td>
        <td class="n">${m.hold ? "hold" : int(m.order_before)}</td><td class="n big-n">${m.hold ? "hold" : int(m.order_after)}${m.extra_order ? ` <span class="up">${signed(m.extra_order)}</span>` : ""}</td>
        <td>${pill(m.status, true)}</td></tr>`).join("")}
      </tbody></table></div>
      <p class="note">Stock and recipes from your Raw material calculator. Orders round up to 1 kg, as in your sheet. Hold means the sheet has no stock figure for that line. The moisture loss is added to raw base, as in your Calculator tab.</p>`
      : `<p class="note">No extra materials: the surge adds no packets.</p>`}
    <h3 class="sub-h">Pouches against the packaging order</h3>
    <div class="scroll"><table><thead><tr><th>SKU</th><th class="n">Pouches with the surge</th><th class="n">PI pouches</th><th class="n">Spare or short</th><th>Plan only</th><th>With the surge</th></tr></thead><tbody>
      ${G.packaging.rows.map((x) => `<tr><td class="name${stCell(x.status)}">${esc(x.label)}</td><td class="n">${int(x.units)}</td><td class="n">${int(x.pi_pouches)}</td>
        <td class="n"><span class="${x.surplus < 0 ? "down" : "up"}">${signed(x.surplus)}</span></td><td>${pill(x.status_before)}</td><td>${pill(x.status, true)}</td></tr>`).join("")}
    </tbody></table></div>
    <ul class="notes">${G.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>`;
}
const SURGE_GROUP = { raw: "Raw material", seasoning: "Seasoning", chip_rolls: "Chip roll", makhana_rolls: "Makhana roll" };

/* ------------------------------------------------------------------ materials */
let matSeq = 0;
async function showMaterials() {
  $$("#mat-mode button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === matIn.mode)));
  $("#mat-loss").checked = matIn.apply_loss;
  $("#mat-loss-text").textContent = `Add the ${pct(ST.defaults.loss, 0)} moisture loss to raw base`;
  $("#mat-all").checked = matIn.showAll;
  const custom = matIn.mode === "custom";
  $("#mat-inputs").hidden = !custom; $("#mat-clear").hidden = !custom;
  if (custom) renderPacketInputs();
  await loadMaterials();
}
function renderPacketInputs() {
  const box = $("#mat-inputs");
  const sold = new Set(ST.skus.map((s) => `${s.flavour}|${s.product}`));
  const row = (fl) => `<div class="pk-row"><span class="fl">${esc(fl)}</span>
    ${["chips", "makhana"].map((p) => {
      const k = `${fl}|${p}`;
      return `<input class="input cell${sold.has(k) ? " sold" : ""}" type="number" min="0" max="50000000" step="100" inputmode="numeric" placeholder="0"
        data-pk="${esc(k)}" value="${matIn.packets[k] ? esc(matIn.packets[k]) : ""}" aria-label="${esc(fl)} ${p} packets${sold.has(k) ? ", sold today" : ""}">`;
    }).join("")}</div>`;
  box.innerHTML = `<div class="pk-grid">
    ${[0, 1].map(() => `<div class="pk-head"><span>Flavour</span><span>Chips packets</span><span>Makhana packets</span></div>`).join("")}
    ${ST.flavours.map(row).join("")}</div>
    <p class="pk-key"><i></i>Green outline: one of the 8 SKUs sold today. The other flavours have recipes in your sheet and can be typed too. This counts as one production run.</p>`;
  // the two header rows only make sense with two columns; hide the second on one column
  const heads = $$(".pk-head", box);
  if (heads[1] && getComputedStyle($(".pk-grid", box)).gridTemplateColumns.split(" ").length < 2) heads[1].remove();
}
function matBody() {
  const b = { mode: matIn.mode, apply_loss: matIn.apply_loss, stock: matIn.stock };
  if (matIn.mode === "custom") b.packets = matIn.packets;
  else { if (planIn.target) b.target = planIn.target; if (planIn.through) b.through = planIn.through; }
  return b;
}
async function loadMaterials() {
  const seq = ++matSeq;
  let M;
  try { M = await post("/api/materials", matBody()); }
  catch (e) { if (seq === matSeq) $("#mat-source").innerHTML = `<span class="err">${esc(e.message)}</span>`; return; }
  if (seq === matSeq) renderMaterials(M);
}

function renderMaterials(M) {
  const single = M.single_run;
  const C = M.calculator;
  $("#mat-source").innerHTML = single
    ? `One production run of <b>${int(C.total.packets)}</b> packets at ${int(M.pack_g)} g a packet.`
    : `Packets from the production plan: <b>${int(M.source.target)}</b> over January and February, split by sales to ${esc(dShort(M.source.through))}, at your sheet's case size. <a href="#plan">Change the target</a>.`;
  const lc = M.loss_choice;
  $("#mat-loss-note").innerHTML = `<b>Open question for you: does the ${pct(M.loss, 0)} moisture loss apply?</b>
    With the loss: ${kg(lc.with_loss.raw_rice_chips)} kg raw rice chips and ${kg(lc.with_loss.makhana)} kg makhana.
    Without it: ${kg(lc.without_loss.raw_rice_chips)} kg and ${kg(lc.without_loss.makhana)} kg.
    The switch above is ${M.apply_loss ? "on, as in your Calculator tab" : "off, as in your Requirements tab"}. Oil and seasoning are the same either way.`;

  const P = C.purchase;
  $("#mat-tiles").innerHTML = [
    ["Raw rice chips", P.raw_rice_chips, M.apply_loss ? "includes the moisture loss" : "finished weight, no loss added"],
    ["Raw makhana", P.makhana, M.apply_loss ? "includes the moisture loss" : "finished weight, no loss added"],
    ["Oil", P.oil, "chips and makhana together"],
    ["Seasoning", P.seasoning, "all flavours together"],
  ].map(([k, v, s]) => `<div class="tile"><div class="k">${esc(k)} needed</div><div class="v">${kg(v)} <small>kg</small></div><div class="s">${esc(s)}</div></div>`).join("");

  // one table: stock you can change, and the order that follows from it
  const O = M.order, S = M.stock;
  const okey = (o) => `${o.kind}|${o.label}`;
  const orders = new Map([...O.seasoning, ...O.raw, ...O.chip_rolls, ...O.makhana_rolls].map((o) => [okey(o), o]));
  const allO = [...orders.values()];
  const totalOrder = allO.reduce((a, o) => a + (o.order || 0), 0);
  const reds = allO.filter((o) => o.status && o.status.colour === "red").length;
  const holds = allO.filter((o) => o.hold).length;
  $("#mat-order-sub").textContent = allO.length
    ? `${int(totalOrder)} kg across ${allO.length} lines. ${reds} need buying now.${holds ? ` ${holds} waiting for a stock figure.` : ""}`
    : "";
  const cols = single ? 6 : 8;
  const oRow = (l) => {
    const o = orders.get(okey(l));
    const over = Object.prototype.hasOwnProperty.call(matIn.stock, l.stock_key);
    const st = (o && o.status) || l.status;
    const orderCell = !o ? `<span class="zero">none</span>` : o.hold ? `<span class="pill p-grey">Enter stock</span>` : int(o.order);
    return `<tr><td class="name${stCell(st)}">${esc(l.label)}</td>
      <td class="n"><input class="input cell${over ? " changed" : ""}" type="number" min="0" step="0.1" inputmode="decimal" data-stock="${esc(l.stock_key)}"
        value="${l.stock == null ? "" : esc(l.stock)}" placeholder="Enter" aria-label="Stock of ${esc(l.label)} in kg"></td>
      <td class="n">${kg(l.need)}</td>
      <td class="n big-n">${orderCell}</td>
      ${single ? "" : `<td class="n">${o && !o.hold ? int(o.jan) : ""}</td><td class="n">${o && !o.hold ? int(o.feb) : ""}</td>`}
      <td class="n">${o ? (o.hold ? "" : kg(o.left)) : kg(l.left)}</td><td>${pill(st, true)}</td></tr>`;
  };
  const keep = (l) => matIn.showAll || l.need > 0 || orders.has(okey(l));
  const oGroup = (title, rows) => { const r = rows.filter(keep); return r.length ? `<tr class="group"><th colspan="${cols}">${esc(title)}</th></tr>${r.map(oRow).join("")}` : ""; };
  const hidden = [...S.seasoning, ...S.chip_rolls, ...S.makhana_rolls].filter((l) => !keep(l)).length;
  const changed = Object.keys(matIn.stock).length;
  $("#mat-order").innerHTML = allO.length || matIn.showAll ? `<table><thead><tr><th>Item</th><th class="n">Stock kg</th><th class="n">Need kg</th><th class="n">Order kg</th>
    ${single ? "" : `<th class="n">For January</th><th class="n">For February</th>`}
    <th class="n">Left after</th><th>Status</th></tr></thead><tbody>
    ${oGroup("Seasoning", S.seasoning)}${oGroup("Raw materials", S.other)}${oGroup("Rice chip rolls, printed", S.chip_rolls)}${oGroup("Makhana rolls, printed", S.makhana_rolls)}
    </tbody></table>
    <p class="note">Each order rounds up to the next kg. Rolls are in kg at ${int(S.pouches_per_kg)} pouches a kg. Stock is used in January first.${matIn.showAll || !hidden ? "" : ` ${hidden} lines with no need are hidden.`}
    ${changed ? ` <button class="btn ghost small" id="stock-reset" type="button">Put back your sheet's stock (${changed} changed)</button>` : ""}</p>`
    : `<p class="empty">Type packet counts above to get an order list.</p>`;

  // by flavour
  const fRow = (r) => `<tr><td class="name">${esc(r.flavour)}</td><td class="n">${int(r.packets)}</td><td class="n">${kg(r.packed_kg)}</td><td class="n">${kg(r.raw_base_kg)}</td>
    <td class="n">${kg(r.oil_kg)}</td><td class="n">${kg(r.seasoning_kg)}</td><td class="n">${kg(r.loss_kg)}</td>
    <td class="n muted">${pct(r.base_pct, 0)} / ${pct(r.oil_pct, 0)} / ${pct(r.spice_pct, 0)}</td></tr>`;
  const tRow = (label, t) => `<tr class="total"><td>${esc(label)}</td><td class="n">${int(t.packets)}</td><td class="n">${kg(t.packed_kg)}</td><td class="n">${kg(t.raw_base_kg)}</td>
    <td class="n">${kg(t.oil_kg)}</td><td class="n">${kg(t.seasoning_kg)}</td><td class="n">${kg(t.loss_kg)}</td><td></td></tr>`;
  const fGroup = (title, rows, t) => {
    const r = rows.filter((x) => matIn.showAll || x.packets > 0);
    return `<tr class="group"><th colspan="8">${esc(title)}</th></tr>${r.length ? r.map(fRow).join("") : `<tr><td colspan="8" class="muted">No packets.</td></tr>`}${tRow(title + " total", t)}`;
  };
  $("#mat-flavours").innerHTML = `<table><thead><tr><th>Flavour</th><th class="n">Packets</th><th class="n">Packed kg</th><th class="n">Raw base kg</th><th class="n">Oil kg</th>
    <th class="n">Seasoning kg</th><th class="n">Loss kg</th><th class="n">Base / oil / spice</th></tr></thead><tbody>
    ${fGroup("Rice chips", C.chips, C.chips_total)}${fGroup("Makhana", C.makhana, C.makhana_total)}${tRow("Everything", C.total)}</tbody></table>`;
  $("#mat-notes").innerHTML = (M.notes || []).map((n) => `<li>${esc(n)}</li>`).join("");
}

/* ------------------------------------------------------------------ checks */
const LEVEL = { error: ["p-red", "Error"], warning: ["p-amb", "Warning"], note: ["p-grey", "Note"], ok: ["p-grn", "Checked"] };
const val = (v) => (v == null ? `<span class="zero">empty</span>` : typeof v === "number" ? NF4.format(v) : esc(v));

async function showChecks() {
  if (!cache.checks) {
    $("#checks-issues").innerHTML = `<p class="loading">Loading…</p>`;
    cache.checks = await api("/api/checks");
  }
  const K = cache.checks, t = K.totals;
  const differ = t.formula_checked - t.formula_ok;
  const typedDiff = t.typed_checked - t.typed_ok;
  renderSheetFiles(K);
  renderFix(K, differ);
  $("#checks-sub").textContent = `Every formula cell in your three workbooks, compared with a fresh calculation from the raw rows. Run ${dLong(K.generated)} at ${String(K.generated).slice(11, 16)}.`;
  $("#checks-tiles").innerHTML = [
    ["", "Formula cells checked", `${int(t.formula_checked)} <small>of ${int(t.formula_cells)}</small>`, t.unchecked ? `${int(t.unchecked)} could not be checked` : "none left out"],
    ["grn", "Match the recalculation", int(t.formula_ok), "stored value equals the fresh one"],
    [differ ? "red" : "grn", "Differ", int(differ), differ ? "listed cell by cell below" : "nothing to fix"],
    [typedDiff ? "red" : "grn", "Typed copies checked", int(t.typed_checked), typedDiff ? `${int(typedDiff)} differ from their source` : "all equal their source today"],
  ].map(([c, k, v, s]) => `<div class="tile ${c}"><div class="k">${esc(k)}</div><div class="v">${v}</div><div class="s">${esc(s)}</div></div>`).join("");

  const D = K.decisions || [];
  $("#checks-decisions-panel").hidden = !D.length;
  $("#checks-decisions").innerHTML = D.map((d) => `<div class="decision"><h3>${esc(d.title)}</h3><p>${esc(d.detail)}</p>
    ${(d.rows || []).length ? `<div class="scroll"><table><thead><tr><th>Material</th><th class="n">Requirements tab, kg</th><th class="n">Calculator, kg</th><th class="n">Gap, kg</th></tr></thead><tbody>
      ${d.rows.map((r) => `<tr><td class="name">${esc(r.material)}</td><td class="n">${kg(r.requirements_tab)}</td><td class="n">${kg(r.calculator)}</td><td class="n big-n">${kg(r.gap)}</td></tr>`).join("")}</tbody></table></div>` : ""}
    ${d.note ? `<p class="note">${esc(d.note)}</p>` : ""}</div>`).join("");

  renderStructure(K.structure);

  const titles = Object.fromEntries(K.workbooks.map((w) => [w.key, w.title]));
  const wbName = (k) => titles[k] || String(k).split(" and ").map((x) => titles[x] || x).join(" and ");
  $("#checks-issues").innerHTML = (K.issues || []).map((i) => {
    const [cls, word] = LEVEL[i.level] || LEVEL.note;
    const cells = i.cells || [];
    return `<div class="issue"><div><span class="pill ${cls}">${word}</span></div><div>
      <h3>${esc(i.title)}</h3><p>${esc(i.detail)}</p>
      <div class="where">${esc(wbName(i.workbook))}, tab ${esc(i.sheet)}</div>
      ${cells.length ? `<div class="cells">Cells: ${esc(cells.slice(0, 24).join(", "))}${cells.length > 24 ? ` and ${cells.length - 24} more` : ""}</div>` : ""}
      ${i.fix ? fixBox(i.fix) : ""}</div></div>`;
  }).join("");

  $("#checks-sheets").innerHTML = `<table><thead><tr><th>Workbook</th><th>Tab</th><th class="n">Formula cells</th><th class="n">Checked</th><th class="n">Match</th><th class="n">Differ</th><th class="n">Typed copies checked</th><th>Result</th></tr></thead><tbody>
    ${K.workbooks.map((w) => w.sheets.map((s, j) => {
      const dif = s.formula_checked - s.formula_ok, td = s.typed_checked - s.typed_ok;
      return `<tr><td class="name">${j === 0 ? esc(w.title) : ""}</td><td>${esc(s.name)}</td><td class="n">${int(s.formula_cells)}</td><td class="n">${int(s.formula_checked)}</td>
        <td class="n">${int(s.formula_ok)}</td><td class="n">${dif ? `<span class="down">${int(dif)}</span>` : "0"}</td>
        <td class="n">${s.typed_checked ? `${int(s.typed_ok)} of ${int(s.typed_checked)}` : `<span class="zero">none</span>`}</td>
        <td>${dif || td ? `<span class="pill p-red">${int(dif + td)} differ</span>` : `<span class="pill p-grn">All match</span>`}</td></tr>`;
    }).join("")).join("")}
    <tr class="total"><td>All three workbooks</td><td></td><td class="n">${int(t.formula_cells)}</td><td class="n">${int(t.formula_checked)}</td><td class="n">${int(t.formula_ok)}</td>
      <td class="n">${int(differ)}</td><td class="n">${int(t.typed_ok)} of ${int(t.typed_checked)}</td><td></td></tr></tbody></table>`;

  const blocks = [];
  K.workbooks.forEach((w) => w.sheets.forEach((s) => {
    if (!s.differences.length) return;
    const id = `diff-${w.key}-${s.name.replace(/\W+/g, "-")}`;
    blocks.push(`<div class="diff-block"><button class="diff-toggle" type="button" aria-expanded="false" aria-controls="${id}">
      ${esc(w.title)}, tab ${esc(s.name)} <span>${s.differences.length} cells differ</span></button>
      <div class="diff-body scroll" id="${id}" hidden><table><thead><tr><th>Cell</th><th>What it is</th><th class="n">Your sheet</th><th class="n">Recalculated</th><th>Why</th></tr></thead><tbody>
      ${s.differences.map((d) => `<tr><td class="mono">${esc(d.cell)}</td><td>${esc(d.what)}${d.formula ? "" : ` <span class="tag tag-soft">typed</span>`}</td>
        <td class="n down">${val(d.theirs)}</td><td class="n up">${val(d.ours)}</td><td>${esc(d.why)}</td></tr>`).join("")}</tbody></table></div></div>`);
  }));
  $("#checks-diffs").innerHTML = blocks.length ? blocks.join("") : `<p class="all-clear">No cell differs from the recalculation.</p>`;
  const un = K.workbooks.flatMap((w) => w.unchecked_formula_cells || []);
  $("#checks-foot").textContent = (un.length ? `Formula cells not checked: ${un.slice(0, 30).join(", ")}. ` : "") +
    "How it works: each formula cell's stored value is compared with a value worked out from the raw sale lines and the sheet's own inputs, using the rule the tab states. Flipkart Minutes and BigBasket have no raw rows, so their typed totals are not checked.";
}

function renderStructure(R) {
  const box = $("#structure");
  if (!R || R.error || !(R.items || []).length) {
    box.innerHTML = `<p class="note">${R && R.error ? "The layout review could not run: " + esc(R.error) : "No layout review for these files yet."}</p>`;
    return;
  }
  const S = R.summary || {};
  const bits = [[S.errors, "causing errors"], [S.change, "worth changing"], [S.minor, "minor"], [S.good, "good"]].filter(([n]) => n);
  $("#structure-sub").textContent = `${bits.map(([n, w]) => `${int(n)} ${w}`).join(", ")}. Each point is counted from your files. The advice under it is a suggestion; the app changes nothing.`;
  const items = R.items.map((i) => `<div class="issue struct">
      <div>${pill({ colour: i.colour, word: i.word })}</div>
      <div><h3>${esc(i.practice)}</h3><p>${esc(i.found)}</p>
        ${i.why ? `<p class="struct-why"><b>Why it matters.</b> ${esc(i.why)}</p>` : ""}
        ${i.better ? `<p class="struct-better"><b>A better way.</b> ${esc(i.better)}</p>` : ""}
        ${(i.examples || []).length ? `<details class="struct-ex"><summary>Details (${i.examples.length})</summary><ul>${i.examples.map((e) => `<li>${esc(e)}</li>`).join("")}</ul></details>` : ""}
      </div></div>`).join("");
  const layout = (R.layout || []).length ? `<h3 class="mini-h">A cleaner layout, if you want one</h3>
    <p class="note struct-lead">Each fact kept once, and every report worked out from it. This is how the app already holds your data inside, so moving the sheets to it would not change any number.</p>
    <div class="scroll"><table><thead><tr><th>Tab</th><th>Holds</th><th>Replaces</th></tr></thead><tbody>
      ${R.layout.map((t) => `<tr><td class="name">${esc(t.tab)}</td><td>${esc(t.holds)}</td><td class="muted">${esc(t.replaces)}</td></tr>`).join("")}
    </tbody></table></div>` : "";
  box.innerHTML = items + layout;
}

/* ------------------------------------------------------------------ sheet check: drop, fix, save */
function renderSheetFiles(K) {
  const files = K.files || [];
  $("#sheet-files").innerHTML = files.map((f) => {
    const up = f.source === "upload";
    return `<li><b>${esc(f.title)}</b><span class="pill ${up ? "p-grn" : "p-grey"}">${up ? "Dropped here" : "Starting copy"}</span>
      <span class="src">${up ? `${esc(f.name)}, dropped ${esc(dLong(f.at))} at ${esc(String(f.at).slice(11, 16))}` : "The copy the app started with."}</span></li>`;
  }).join("");
  $("#sheet-reset").hidden = !files.some((f) => f.source === "upload");
}

function renderFix(K, differ) {
  const panel = $("#fix-panel"), F = K.fixable || [], last = K.last_fix;
  const yours = [...(K.left_alone || []).map((x) => x.title), ...(K.decisions || []).map((d) => d.title)];
  panel.hidden = false;
  panel.classList.toggle("ok", !F.length);
  const saves = K.saves_to_desktop;
  let head;
  if (F.length) {
    head = `<h2>${differ ? `${int(differ)} cells differ. ` : ""}${F.length === 1 ? "One finding" : `${F.length} findings`} can be fixed here.</h2>
      <div class="fix-cols">
        <div><h3>Fix all will</h3><ul>${F.map((x) => `<li>${esc(x.title)}</li>`).join("")}</ul></div>
        ${yours.length ? `<div><h3>Left as it is: your call</h3><ul>${yours.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
      </div>
      <div class="fix-actions">
        <button class="btn big" id="fix-btn" type="button"${K.can_fix ? "" : " disabled"}>${saves ? "Fix all and save to Desktop" : "Fix all"}</button>
        <span class="why">${K.can_fix
          ? "Your files are not touched. Corrected copies, a list of every changed cell and a fresh check of the copies are made. Takes about a minute."
          : "Fixing needs LibreOffice for the recalculation, and this server does not have it. Run the app on the laptop to fix."}</span>
      </div>`;
  } else {
    head = `<h2>${differ ? `${int(differ)} cells differ, but none of it is something the app can fix on its own.` : "No error to fix."}</h2>
      ${yours.length ? `<div class="fix-cols"><div><h3>Waiting for your call</h3><ul>${yours.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div></div>` : ""}`;
  }
  panel.innerHTML = head + (last ? fixDone(last) : "");
}

function fixDone(r) {
  const a = r.after;
  const where = r.saved_to
    ? `<p class="good"><b>Saved to your Desktop</b>, in the folder:</p><div class="path">${esc(r.saved_to)}</div>`
    : `<p><b>The corrected files are ready.</b> Save them, then unzip.</p>`;
  return `<div class="fix-done">
    ${where}
    <p>Check on the corrected copies: <b>${int(a.checked)} formula cells checked, ${int(a.differ)} differ</b>${a.typed_differ ? `, ${int(a.typed_differ)} typed copies differ` : ""}. ${int(r.cells_changed)} cells changed.</p>
    ${a.differ ? `<p class="bad">Some cells still differ after the fix. Do not send these copies; look at the list below first.</p>` : ""}
    <ul>${r.files.map((f) => `<li>${esc(f.name)}${f.cells ? ` <span class="why">(${int(f.cells)} cells changed)</span>` : ""}</li>`).join("")}<li>${esc(r.change_list)} <span class="why">(Summary tab, and an Every cell tab)</span></li></ul>
    <div class="fix-actions">
      <button class="btn ${r.saved_to ? "ghost small" : "big"}" type="button" data-save-zip="${esc(r.zip_name)}">${r.saved_to ? "Also save as a zip" : "Save to Desktop"}</button>
      ${(r.skipped || []).length ? `<span class="why">Left as typed: ${esc(r.skipped.join(" "))}</span>` : ""}
    </div></div>`;
}

async function uploadSheets(list) {
  const files = [...(list || [])].filter(Boolean);
  if (!files.length) return;
  const out = $("#sheet-out");
  out.innerHTML = `<span class="muted">Reading ${files.length === 1 ? esc(files[0].name) : `${files.length} files`}…</span>`;
  const got = [], bad = [];
  for (const f of files) {
    try { got.push(await api("/api/sheets/upload?name=" + encodeURIComponent(f.name), { method: "POST", body: f })); }
    catch (e) { bad.push(`${f.name}: ${e.message}`); }
  }
  let html = bad.map((b) => `<p class="bad">${esc(b)}</p>`).join("");
  if (got.length) {
    out.innerHTML = html + `<span class="muted">Checking every formula…</span>`;
    try {
      const r = await post("/api/sheets/check");
      html += `<p class="good">Checked: ${got.map((g) => `${esc(g.title)} (${esc(g.name)})`).join(", ")}.</p>` +
        `<p>The other tabs now run on these files. Sales in the app run to <b>${esc(dLong(r.app.data_through))}</b>.</p>`;
      await sheetsChanged();
    } catch (e) { html += `<p class="bad">${esc(e.message)}</p>`; }
  }
  out.innerHTML = html;
  $("#sheet-input").value = "";
}

// New workbooks: forget inputs typed against the old ones and reload every tab's data.
async function sheetsChanged() {
  cache.checks = null; invalidate();
  planIn.target = null; planIn.case_size = null; planIn.through = null;
  matIn.packets = {}; matIn.stock = {};
  await loadState(); await showChecks();
}

async function runFix() {
  const btn = $("#fix-btn");
  btn.disabled = true; btn.textContent = "Fixing… about a minute";
  try {
    const r = await post("/api/sheets/fix");
    cache.checks = null; await showChecks();
    toast(r.saved_to ? "Saved to your Desktop." : "Fixed. Press Save to Desktop.");
    $("#fix-panel").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    toast("Could not fix: " + e.message, true);
    btn.disabled = false; btn.textContent = "Fix all";
  }
}

async function saveZip(name) {
  // Chrome and Edge open the save box on the Desktop. Other browsers save to Downloads.
  let handle = null;
  if (window.showSaveFilePicker) {
    try {
      handle = await window.showSaveFilePicker({ startIn: "desktop", suggestedName: name,
        types: [{ description: "Zip file", accept: { "application/zip": [".zip"] } }] });
    } catch (e) { if (e.name === "AbortError") return; handle = null; }
  }
  try {
    const r = await fetch("/api/sheets/fixed.zip");
    if (!r.ok) throw new Error(r.status === 404 ? "Nothing has been fixed yet." : String(r.status));
    const blob = await r.blob();
    if (handle) { const w = await handle.createWritable(); await w.write(blob); await w.close(); toast("Saved."); return; }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  } catch (e) { toast("Could not save: " + e.message, true); }
}

/* ------------------------------------------------------------------ search */
async function runSearch(q) {
  const out = $("#search-out");
  out.hidden = false;
  out.innerHTML = `<p class="loading">Working it out…</p>`;
  let R;
  try { R = await api("/api/search?q=" + encodeURIComponent(q)); }
  catch (e) { out.innerHTML = `<p class="err">Search failed: ${esc(e.message)}</p>`; return; }
  const close = `<button class="btn ghost small" type="button" data-so="close">Close</button>`;
  if (!R.ok) {
    out.innerHTML = `<div class="so-head"><h2>${esc(R.message || "No answer.")}<small>You asked: ${esc(R.question || q)}</small></h2><div class="so-actions">${close}</div></div>
      <div class="chips">${(R.examples || ST.examples || []).map((e) => `<button class="chip-btn" type="button" data-example="${esc(e)}">${esc(e)}</button>`).join("")}</div>`;
    return;
  }
  const tabName = { tracker: "Daily sales tracker", plan: "Production plan", materials: "Raw material calculator" }[R.tab] || R.tab;
  const via = R.via === "claude" ? "read by Claude" : "read by rules";
  const head = `<div class="so-head"><h2>Understood as: ${esc(R.understood)}<small>You asked: ${esc(R.question)}</small></h2>
    <div class="so-actions"><span class="tag tag-soft" title="How the question was turned into a calculation. The numbers always come from the calculation.">${via}</span>
    <button class="btn small leaf" type="button" data-so="open">Open in ${esc(tabName)}</button>${close}</div></div>`;
  const tile = (k, v, s = "") => `<div class="tile"><div class="k">${esc(k)}</div><div class="v">${v}</div>${s ? `<div class="s">${esc(s)}</div>` : ""}</div>`;
  const V = R.view;
  let body = "";
  if (R.tool === "sales") {
    body = `<div class="so-tiles">${tile("Units", int(V.units), `${V.days} day${V.days > 1 ? "s" : ""}, ${dShort(V.start)} to ${dShort(V.end)}`)}${tile("Revenue", rs(V.revenue), "MRP GMV minus brand fund")}
      ${tile("A day", NF1.format(V.units / Math.max(1, V.days)) + " <small>units</small>")}</div>
      <div class="scroll"><table><thead><tr><th>SKU</th><th class="n">Units</th><th class="n">Revenue</th><th class="n">Days with a sale</th></tr></thead><tbody>
      ${V.rows.map((r) => `<tr><td class="name">${esc(r.label)}<small>${esc(r.name)}</small></td><td class="n big-n">${int(r.units)}</td><td class="n">${rs(r.revenue)}</td><td class="n">${int(r.days_with_sales)} of ${V.days}</td></tr>`).join("")}
      ${V.rows.length > 1 ? `<tr class="total"><td>Total</td><td class="n">${int(V.units)}</td><td class="n">${rs(V.revenue)}</td><td></td></tr>` : ""}</tbody></table></div>`;
  } else if (R.tool === "plan") {
    body = `<div class="so-tiles">${tile("Target", int(V.target))}${tile("Cases per month", int(V.cases_per_month))}${tile("Packets planned", int(V.packets), `${int(V.jan)} each month`)}</div>
      <div class="scroll"><table><thead><tr><th>SKU</th><th class="n">Sales share</th><th class="n">January</th><th class="n">February</th><th class="n">Total packets</th><th>Production call</th></tr></thead><tbody>
      ${V.rows.map((r) => `<tr><td class="name${stCell(r.call)}">${esc(r.label)}</td><td class="n">${pct(r.share)}</td><td class="n">${int(r.jan)}</td><td class="n">${int(r.feb)}</td><td class="n big-n">${int(r.packets)}</td><td>${pill(r.call)}</td></tr>`).join("")}
      <tr class="total"><td>Total</td><td class="n">100.0%</td><td class="n">${int(V.jan)}</td><td class="n">${int(V.feb)}</td><td class="n">${int(V.packets)}</td><td></td></tr></tbody></table></div>`;
  } else {
    const P = V.calculator.purchase, C = V.calculator;
    const lines = [...V.order.seasoning, ...V.order.raw, ...V.order.chip_rolls.map((o) => ({ ...o, label: o.label + " chip roll" })), ...V.order.makhana_rolls.map((o) => ({ ...o, label: o.label + " makhana roll" }))].filter((o) => o.need > 0);
    const used = [...C.chips.map((r) => ({ ...r, p: "chips" })), ...C.makhana.map((r) => ({ ...r, p: "makhana" }))].filter((r) => r.packets > 0);
    body = `<div class="so-tiles">${tile("Raw rice chips", kg(P.raw_rice_chips) + " <small>kg</small>")}${tile("Raw makhana", kg(P.makhana) + " <small>kg</small>")}
      ${tile("Oil", kg(P.oil) + " <small>kg</small>")}${tile("Seasoning", kg(P.seasoning) + " <small>kg</small>")}</div>
      ${R.tool === "materials" && used.length <= 6 ? `<div class="scroll"><table><thead><tr><th>Product</th><th class="n">Packets</th><th class="n">Packed kg</th><th class="n">Raw base kg</th><th class="n">Oil kg</th><th class="n">Seasoning kg</th><th class="n">Loss kg</th></tr></thead><tbody>
        ${used.map((r) => `<tr><td class="name">${esc(r.flavour)} ${r.p}</td><td class="n">${int(r.packets)}</td><td class="n">${kg(r.packed_kg)}</td><td class="n">${kg(r.raw_base_kg)}</td><td class="n">${kg(r.oil_kg)}</td><td class="n">${kg(r.seasoning_kg)}</td><td class="n">${kg(r.loss_kg)}</td></tr>`).join("")}</tbody></table></div>` : ""}
      <div class="scroll" style="margin-top:10px"><table><thead><tr><th>What to order</th><th class="n">Order kg</th><th class="n">Need kg</th><th class="n">Stock kg</th><th>Status</th></tr></thead><tbody>
      ${lines.map((o) => `<tr><td class="name${stCell(o.status)}">${esc(o.label)}</td><td class="n big-n">${o.hold ? `<span class="pill p-grey">Enter stock</span>` : int(o.order)}</td><td class="n">${kg(o.need)}</td>
        <td class="n">${o.stock == null ? `<span class="zero">none entered</span>` : kg(o.stock)}</td><td>${pill(o.status)}</td></tr>`).join("")}</tbody></table></div>
      <p class="note">Raw base includes the ${pct(V.loss, 0)} moisture loss, as in your Calculator tab. Stock is from your sheet.</p>`;
  }
  out.innerHTML = head + body;
  out._result = R;
  out.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
}

function openSearchResult(R) {
  const a = R.args || {};
  if (R.tool === "plan") { if (a.target) planIn.target = a.target; planIn.through = null; }
  else if (R.tool === "materials" && a.mode === "custom") { matIn.mode = "custom"; matIn.packets = { ...a.packets }; }
  else if (R.tool === "materials" || R.tool === "order") { matIn.mode = "plan"; if (a.target) planIn.target = a.target; }
  else if (R.tool === "sales" && R.view && R.view.end) { const [y, m] = parts(R.view.end); trackIn.year = y; trackIn.month = m; }
  $("#search-out").hidden = true;
  const want = "#" + R.tab;
  if (location.hash === want) show(R.tab); else location.hash = want;
}

/* ------------------------------------------------------------------ events */
function wire() {
  addEventListener("hashchange", route);
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-scroll]"); if (!a) return;
    pendingScroll = a.dataset.scroll;
    if (a.getAttribute("href") === location.hash || (a.getAttribute("href") === "#today" && !location.hash)) { e.preventDefault(); scrollPending(); }
  });
  $("#search-form").addEventListener("submit", (e) => { e.preventDefault(); const q = $("#search-input").value.trim(); if (q) runSearch(q); });
  $("#search-out").addEventListener("click", (e) => {
    const ex = e.target.closest("[data-example]");
    if (ex) { $("#search-input").value = ex.dataset.example; runSearch(ex.dataset.example); return; }
    const b = e.target.closest("[data-so]"); if (!b) return;
    if (b.dataset.so === "close") $("#search-out").hidden = true;
    else if ($("#search-out")._result) openSearchResult($("#search-out")._result);
  });

  // fetch tab
  $("#fetch-now").addEventListener("click", startFetch);
  $("#reset-box").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.reset === "ask") { resetAsk(); return; }
    if (b.dataset.reset === "cancel") { resetIdle(); $("[data-reset=ask]").focus(); return; }
    if (b.dataset.reset !== "yes") return;
    if (fetchRunning) { toast("Wait for the fetch to finish first.", true); return; }
    b.disabled = true; b.textContent = "Resetting…";
    try {
      await post("/api/reset"); invalidate(); matIn.stock = {}; planIn.through = null;
      await loadState(); $("#fetch-banner").hidden = true; $("#fetch-log-panel").hidden = true; $("#upload-out").innerHTML = "";
      resetIdle(); toast("Back to the starting data."); show(current());
    } catch (err) { toast("Could not reset: " + err.message, true); resetAsk(); }
  });
  $("#setup").addEventListener("toggle", () => { if ($("#setup").open) loadWhere(); });
  $("#portal-cards").addEventListener("click", (e) => {
    if (!e.target.closest("[data-open-setup]")) return;
    const d = $("#setup"); d.open = true;
    d.scrollIntoView({ block: "start", behavior: calm() ? "auto" : "smooth" });
    const sel = $("#portal-settings select"); if (sel) setTimeout(() => sel.focus({ preventScroll: true }), 300);
  });
  $("#portal-settings").addEventListener("change", async (e) => {
    const sel = e.target.closest("[data-route-for]"), tick = e.target.closest("[data-saved-for]");
    if (!sel && !tick) return;
    const card = e.target.closest("[data-portal]"), slug = card.dataset.portal;
    const body = { portal: slug, otp_route: $("[data-route-for]", card).value, use_saved_login: $("[data-saved-for]", card).checked };
    try { await post("/api/portal-settings", body); cache.portals = null; await showFetch(); }
    catch (err) { toast("That setting could not be saved: " + err.message, true); }
  });
  const drop = $("#drop");
  $("#file-input").addEventListener("change", (e) => uploadFile(e.target.files[0]));
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => uploadFile(e.dataTransfer.files[0]));

  // tracker
  $("#tracker-month").addEventListener("change", (e) => { const [y, m] = e.target.value.split("-").map(Number); trackIn.year = y; trackIn.month = m; showTracker().catch((er) => toast(er.message, true)); });
  $("#view-tracker .seg").addEventListener("click", (e) => { const b = e.target.closest("[data-measure]"); if (!b) return; trackIn.measure = b.dataset.measure; showTracker(); });

  // plan
  const planChanged = debounce(() => loadPlan());
  $("#plan-target").addEventListener("input", (e) => { const v = Math.round(Number(e.target.value)); if (v >= 1) { planIn.target = v; planChanged(); } });
  $("#plan-case").addEventListener("input", (e) => { const v = Math.round(Number(e.target.value)); if (v >= 1) { planIn.case_size = v; planChanged(); } });
  $("#plan-through").addEventListener("change", (e) => { planIn.through = e.target.value && e.target.value < ST.data_through ? e.target.value : null; loadPlan(); });
  $("#plan-reset").addEventListener("click", () => { planIn.target = ST.defaults.target; planIn.case_size = ST.defaults.case_size; planIn.through = ST.sheet_plan_through < ST.data_through ? ST.sheet_plan_through : null; showPlan(); });

  // Shark Tank surge
  const surgeChanged = debounce(() => loadSurge());
  $("#surge-air").addEventListener("change", (e) => { surgeIn.air = e.target.value; localStorage.setItem("lickles.surge.air", surgeIn.air); loadSurge(); });
  $("#surge-multiple").addEventListener("input", (e) => { const v = Number(e.target.value); if (v >= 1 && v <= 50) { surgeIn.multiple = v; surgeChanged(); } });
  $("#surge-days").addEventListener("input", (e) => { const v = Math.round(Number(e.target.value)); if (v >= 1 && v <= 14) { surgeIn.days = v; surgeChanged(); } });

  // materials
  $("#mat-mode").addEventListener("click", (e) => { const b = e.target.closest("[data-mode]"); if (!b) return; matIn.mode = b.dataset.mode; showMaterials(); });
  $("#mat-loss").addEventListener("change", (e) => { matIn.apply_loss = e.target.checked; loadMaterials(); });
  $("#mat-all").addEventListener("change", (e) => { matIn.showAll = e.target.checked; loadMaterials(); });
  $("#mat-clear").addEventListener("click", () => { matIn.packets = {}; showMaterials(); });
  const pkChanged = debounce(() => loadMaterials());
  $("#mat-inputs").addEventListener("input", (e) => {
    const k = e.target.dataset.pk; if (!k) return;
    const v = Math.round(Number(e.target.value));
    if (v > 0) matIn.packets[k] = v; else delete matIn.packets[k];
    pkChanged();
  });
  $("#mat-order").addEventListener("change", (e) => {
    const k = e.target.dataset.stock; if (!k) return;
    const raw = e.target.value.trim();
    if (raw === "" || Number(raw) < 0 || Number.isNaN(Number(raw))) delete matIn.stock[k]; else matIn.stock[k] = Number(raw);
    loadMaterials();
  });
  $("#mat-order").addEventListener("click", (e) => { if (e.target.id === "stock-reset") { matIn.stock = {}; loadMaterials(); } });

  // checks
  $("#checks-diffs").addEventListener("click", (e) => {
    const b = e.target.closest(".diff-toggle"); if (!b) return;
    const open = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", String(open)); document.getElementById(b.getAttribute("aria-controls")).hidden = !open;
  });
  $("#print-btn").addEventListener("click", () => print());
  const sdrop = $("#sheet-drop");
  $("#sheet-input").addEventListener("change", (e) => uploadSheets(e.target.files));
  ["dragenter", "dragover"].forEach((t) => sdrop.addEventListener(t, (e) => { e.preventDefault(); sdrop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => sdrop.addEventListener(t, (e) => { e.preventDefault(); sdrop.classList.remove("over"); }));
  sdrop.addEventListener("drop", (e) => uploadSheets(e.dataTransfer.files));
  $("#sheet-reset").addEventListener("click", async () => {
    try { await post("/api/sheets/reset"); $("#sheet-out").innerHTML = ""; await sheetsChanged(); toast("Back on the starting copies, for the check and every tab."); }
    catch (e) { toast("Could not go back: " + e.message, true); }
  });
  $("#fix-panel").addEventListener("click", (e) => {
    if (e.target.closest("#fix-btn")) { runFix(); return; }
    const z = e.target.closest("[data-save-zip]"); if (z) saveZip(z.dataset.saveZip);
  });
}

(async function init() {
  wire();
  try { await loadState(); }
  catch (e) { $("#main").insertAdjacentHTML("afterbegin", `<p class="err">The app could not load its data: ${esc(e.message)}</p>`); return; }
  $("#search-input").placeholder = matchMedia("(max-width: 720px)").matches
    ? "Ask for a number"
    : "Ask for a number, for example: " + ((ST.examples || [])[0] || "plan 2.5 lakh packets");
  route();
})();
