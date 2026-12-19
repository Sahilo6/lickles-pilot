"use strict";
// Lickles ops demo front end. Talks to server.py; every number comes from the Python logic.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const icon = (id) => `<svg class="i" aria-hidden="true"><use href="#i-${id}"/></svg>`;
const inr = (v) => (Math.round(v) < 0 ? "−" : "") + "₹" + Math.abs(Math.round(v)).toLocaleString("en-IN");
const lakh = (v) => (v >= 100000 ? `₹${(v / 100000).toFixed(2)} lakh` : inr(v));
const num = (v) => Math.round(v).toLocaleString("en-IN");
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const d8 = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
const dShort = (iso) => { const d = d8(iso); return `${d.getDate()} ${MONTHS[d.getMonth()]}`; };
const dLong = (iso) => { const d = d8(iso); return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`; };
const SERIES_COLORS = { "Blinkit": "#17352B", "Swiggy Instamart": "#3E6E8E", "Zepto": "#2F7D5B", "Flipkart Minutes": "#D49A1F", "BB Now": "#8A9A92" };
const TYPE_PILL = { "Low stock": "p-red", "Near expiry": "p-amb", "PO at risk": "p-amb" };
const SHORT = (p) => String(p ?? "").replace(/([A-Z][\w ]*?) Popped Lotus Seeds/g, "$1 Makhana").replace(/Brown Rice Chips, (Truffle|Wasabi|Schezwan|Lemon Salt)/g, "$1 Rice Chips");

async function api(path, opts = {}) {
  const r = await fetch(path, opts.body ? { method: "POST", headers: { "Content-Type": "application/json" }, ...opts, body: JSON.stringify(opts.body) } : opts);
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json();
}

let STATE = null;
let lastLeak = null;
let changeReason = null;
let city = "All cities";
let alertFilter = "All";

// ------------------------------------------------------------ routing
const VIEWS = ["today", "fetch", "alerts", "plan", "grow", "ask"];
function route() {
  const v = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "today";
  $$(".view").forEach((el) => el.classList.toggle("on", el.id === `view-${v}`));
  $$(".tab").forEach((t) => (t.dataset.view === v ? t.setAttribute("aria-current", "page") : t.removeAttribute("aria-current")));
  const cur = document.querySelector(`.tab[data-view="${v}"]`);
  if (cur) cur.scrollIntoView({ block: "nearest", inline: "nearest" });
  if (v === "grow") loadGrow();
  window.scrollTo({ top: 0 });
  if (v === "today" && STATE) {
    loadToday();
    if (pendingToday) {
      // Today was hidden when the numbers changed (e.g. during a fetch): play the recount and reorder now.
      const p = pendingToday;
      pendingToday = null;
      setTimeout(() => {
        renderTodayAlerts();
        if (p.from !== null) countTo($("#leak-num"), p.from, p.to, 1100);
      }, 260);
    }
  }
}
window.addEventListener("hashchange", route);
let resizeT;
window.addEventListener("resize", () => { clearTimeout(resizeT); resizeT = setTimeout(() => STATE && loadToday(), 200); });

// ------------------------------------------------------------ toast
let toastTimer;
function toast(html, ms = 4200) {
  const t = $("#toast");
  t.innerHTML = `<span>${html}</span>`;
  t.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("on"), ms);
}

// ------------------------------------------------------------ the leak counter
function countTo(el, from, to, ms = 900) {
  if (from === null || from === to || matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = lakh(to); return; }
  const t0 = performance.now();
  const step = (t) => {
    const p = Math.min(1, (t - t0) / ms);
    const e = 1 - Math.pow(1 - p, 4);
    el.textContent = lakh(from + (to - from) * e);
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// Reorders rows with a short slide so the audience sees what moved.
function flip(container, render) {
  const before = new Map($$("[data-id]", container).map((el) => [el.dataset.id, el.getBoundingClientRect().top]));
  const sigs = new Map($$("[data-id]", container).map((el) => [el.dataset.id, el.dataset.sig]));
  render();
  if (sigs.size) {
    let k = 0;
    $$("[data-id]", container).forEach((el) => {
      if (sigs.get(el.dataset.id) === el.dataset.sig) return;
      const delay = 90 * k++;  // a short stagger so several changed rows read as a sweep
      // Red when the money at risk went up (or the row is new), green when it went down.
      const old = sigs.get(el.dataset.id);
      const worse = old === undefined || parseFloat(el.dataset.sig) > parseFloat(old);
      setTimeout(() => el.classList.add("flash", ...(worse ? ["worse"] : [])), delay);
      setTimeout(() => el.classList.remove("flash", "worse"), delay + 1500);
    });
  }
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  $$("[data-id]", container).forEach((el) => {
    const old = before.get(el.dataset.id);
    if (old === undefined) { el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: "ease-out" }); return; }
    const dy = old - el.getBoundingClientRect().top;
    if (Math.abs(dy) > 2) el.animate([{ transform: `translateY(${dy}px)` }, { transform: "none" }], { duration: 420, easing: "cubic-bezier(.16,1,.3,1)" });
  });
}

// ------------------------------------------------------------ alerts
function alertButtons(a) {
  const b = [];
  if (a.ads_running) {
    b.push(a.ads_paused
      ? `<span class="done-chip">${icon("check")}Ads pause logged ${esc(a.ads_paused)}</span>`
      : `<button class="btn small red" data-act="pause" data-code="${esc(a.code)}" data-plat="${esc(a.platform)}" data-city="${esc(a.city)}">${icon("pause")}Pause ads</button>`);
  }
  if (a.po) {
    const s = a.po_status || "";
    if (s === "Dispatched" || s === "Appointment booked" || s === "Delivered") {
      b.push(`<span class="done-chip">${icon("check")}PO ${esc(a.po)} ${esc(s.toLowerCase())}</span>`);
    } else if (/appointment/i.test(s)) {
      b.push(`<button class="btn small" data-act="po" data-po="${esc(a.po)}" data-status="Appointment booked">${icon("cal")}Mark slot booked</button>`);
    } else {
      b.push(`<button class="btn small" data-act="po" data-po="${esc(a.po)}" data-status="Dispatched">${icon("truck")}Mark ${esc(a.po)} shipped</button>`);
    }
  }
  if (!b.length) b.push(`<button class="btn small ghost" data-act="copy" data-text="${esc(`${a.product}, ${a.platform}, ${a.city}: ${a.what}. ${a.action}.`)}">${icon("copy")}Copy for WhatsApp</button>`);
  return b.join("");
}

function alertRow(a, i) {
  const where = a.platform === "Warehouse" ? "Warehouse" : `${a.platform} · ${a.city}`;
  const label = a.type === "Low stock" && /^Out of stock/.test(a.what) ? "Out of stock" : a.type;
  const lost = a.lost > 0 ? `<small>${inr(a.lost)} lost so far</small>` : `<small>at risk</small>`;
  const sig = [a.at_risk, a.what, a.po_status, a.ads_paused].join("|");
  return `<div class="alert" data-id="${esc(a.id)}" data-sig="${esc(sig)}">
    <div><span class="pill ${TYPE_PILL[a.type] || "p-grey"}">${esc(label)}</span><div class="title">${esc(SHORT(a.product))} · ${esc(where)}</div>
      <div class="what">${esc(SHORT(a.what))}</div>
      <div class="act"><b>Do:</b> ${esc(SHORT(a.action))}</div></div>
    <div class="money ${i === 0 ? "hot" : ""}">${inr(a.at_risk)}${lost}</div>
    <div class="btns">${alertButtons(a)}</div></div>`;
}

const todayOn = () => $("#view-today").classList.contains("on");
let pendingToday = null;

function renderTodayAlerts() {
  flip($("#today-alerts"), () => { $("#today-alerts").innerHTML = STATE.alerts.slice(0, 3).map(alertRow).join(""); });
}

function renderAlerts() {
  const all = STATE.alerts;
  // While Today is hidden, keep its old rows so the reorder can play when it is shown.
  if (todayOn() || !$("#today-alerts").children.length) renderTodayAlerts();
  else if (!pendingToday) pendingToday = { from: null, to: null };
  const seeAll = $("#see-all");
  seeAll.hidden = all.length <= 3;
  seeAll.innerHTML = `See all ${all.length} alerts ${icon("arrow")}`;
  const types = ["All", "Low stock", "Near expiry", "PO at risk"];
  $("#type-seg").innerHTML = types.map((t) => {
    const n = t === "All" ? all.length : all.filter((a) => a.type === t).length;
    return `<button aria-pressed="${t === alertFilter}" data-type="${t}">${t === "Low stock" ? "Stock" : t} (${n})</button>`;
  }).join("");
  const shown = alertFilter === "All" ? all : all.filter((a) => a.type === alertFilter);
  flip($("#all-alerts"), () => {
    $("#all-alerts").innerHTML = shown.length ? shown.map(alertRow).join("") : `<p class="muted" style="padding:18px 0">No alerts of this type today.</p>`;
  });
  const c = $("#alert-count");
  c.hidden = !all.length;
  c.textContent = all.length;
  $("#alerts-title").textContent = `${all.length} alerts`;
}

// ------------------------------------------------------------ state render
function renderState() {
  const s = STATE;
  $("#sample-badge").textContent = `Sample data · sales to ${dShort(s.data_to)}`;
  const leak = s.alerts.reduce((t, a) => t + a.at_risk, 0);
  if (todayOn() || lastLeak === null) countTo($("#leak-num"), lastLeak, leak);
  else pendingToday = { from: pendingToday && pendingToday.from !== null ? pendingToday.from : lastLeak, to: leak };
  $("#leak-lbl").textContent = `at risk today at MRP, in ${s.alerts.length} alert${s.alerts.length === 1 ? "" : "s"}`;
  const delta = $("#leak-delta");
  if (lastLeak !== null && changeReason) {
    const d = leak - lastLeak;
    delta.hidden = Math.abs(d) < 1;
    delta.className = "delta" + (d > 0 ? " up" : "");
    delta.textContent = `${d > 0 ? "+" : "−"}${inr(Math.abs(d))} ${changeReason}`;
    changeReason = null;
  }
  lastLeak = leak;
  renderAlerts();

  // portals
  const latest = s.portals.reduce((m, p) => (p.latest && p.latest > m ? p.latest : m), "");
  $("#portal-sub").textContent = s.fetch_log.length ? `Fetched ${s.fetch_log[0].time} · latest ${dShort(latest)}` : `Latest data ${dShort(latest)} · not fetched today`;
  $("#portal-list").innerHTML = s.portals.map((p) => {
    const fresh = p.latest && p.latest >= s.base_to && p.latest > s.base_to;
    const pill = p.rejected ? `<span class="pill p-red">Rejected</span>` : fresh ? `<span class="pill p-grn">${icon("check")} ${dShort(p.latest)}</span>` : `<span class="pill p-grey">${p.latest ? dShort(p.latest) : "No data"}</span>`;
    return `<li><span>${esc(p.platform)}</span>${pill}</li>`;
  }).join("");
  $("#sold-k").textContent = `Sold on ${dShort(s.data_to)}`;
  $("#sold-v").innerHTML = `${num(s.kpis.units)} units<div style="font-size:18px;font-weight:700;color:var(--muted)">${lakh(s.kpis.value)} of sales</div>`;
  $("#lost-v").textContent = lakh(s.kpis.lost_30d);
  $("#sold-title").textContent = `Units sold on ${dShort(s.data_to)}`;
  $("#message-alerts").textContent = SHORT(s.message);
  $("#min-shelf").value = s.min_shelf;
  $$(".min-shelf-txt").forEach((e) => (e.textContent = s.min_shelf));

  // cities
  $("#city-seg").innerHTML = ["All cities", ...s.cities].map((c) => `<button aria-pressed="${c === city}" data-city="${esc(c)}">${esc(c)}</button>`).join("");

  renderPOs();
  renderAudit();
  renderPlan();
  renderFetchSide();
}

function renderPOs() {
  const s = STATE;
  const changed = new Set(s.audit.filter((a) => a.what.startsWith("PO ")).map((a) => a.what.slice(3)));
  $("#po-table").innerHTML = `<thead><tr><th>PO</th><th>Product</th><th>Platform · city</th><th class="num">Units</th><th>Due</th><th>Expires</th><th>Status</th></tr></thead><tbody>` +
    s.open_pos.map((p) => `<tr class="${changed.has(p.po_id) ? "changed" : ""}"><td class="nowrap"><b>${esc(p.po_id)}</b></td><td class="nowrap">${esc(SHORT(p.product))}</td><td class="nowrap">${esc(p.platform)} · ${esc(p.city)}</td><td class="num">${num(p.qty)}</td><td class="nowrap">${dShort(p.expected_delivery)}</td><td class="nowrap">${dShort(p.po_expiry)}</td>
      <td><select class="input" style="height:34px;font-size:14px" data-po="${esc(p.po_id)}" aria-label="Status of ${esc(p.po_id)}">${s.statuses.map((st) => `<option ${st === p.status ? "selected" : ""}>${st}</option>`).join("")}</select></td></tr>`).join("") + "</tbody>";
}

function renderAudit() {
  const a = STATE.audit;
  $("#audit").innerHTML = a.length
    ? `<table><thead><tr><th>Time</th><th>What</th><th>Change</th><th>By</th></tr></thead><tbody>${a.map((r) => `<tr><td>${esc(r.time)}</td><td>${esc(r.what)}</td><td>${esc(r.change)}</td><td>${esc(r.by)}</td></tr>`).join("")}</tbody></table>`
    : "Nothing changed yet. Mark a PO shipped or pause ads and it shows here.";
}

function renderPlan() {
  const rows = STATE.plan;
  $("#plan-rows").innerHTML = `<div class="plan-row head"><div>Product</div><div class="n">Need, 14 days</div><div class="n">Have</div><div class="n">Gap</div><div>Decision</div></div>` +
    rows.map((r) => {
      const s = r.suggestion;
      const cls = s.startsWith("Make") ? "make" : s.startsWith("Do not") ? "dont" : "none";
      const need = r["demand, next 14 days"] + r["safety buffer"];
      return `<div class="plan-row"><div><div class="prod">${esc(SHORT(r.product))}</div><div class="why">${esc(r.why)}</div></div>
        <div class="n">${num(need)}</div><div class="n">${num(r["stock available"])}</div><div class="n" style="font-weight:700;color:${r.gap > 0 ? "var(--chili-ink)" : "var(--muted)"}">${r.gap > 0 ? num(r.gap) : "none"}</div>
        <div class="decision ${cls}">${esc(s === "No action" ? "Enough stock" : s)}</div></div>`;
    }).join("");
}

// ------------------------------------------------------------ today table + line chart
async function loadToday() {
  const t = await api(`/api/today?city=${encodeURIComponent(city)}`);
  $("#today-table").innerHTML = `<thead><tr><th>Product</th>${t.platforms.map((p) => `<th class="num">${esc(p)}</th>`).join("")}<th class="num">Total</th></tr></thead><tbody>` +
    t.rows.map((r) => `<tr><td><b>${esc(SHORT(r.product))}</b></td>${r.cells.map((c) => `<td class="num ${c.out ? "out" : ""}" ${c.out ? 'title="Out of stock at the end of the day"' : ""}>${num(c.units)}</td>`).join("")}<td class="num"><b>${num(r.total)}</b></td></tr>`).join("") + "</tbody>";
  lineChart($("#line-chart"), t.series);
}

function lineChart(el, s) {
  const W = Math.max(320, Math.round(el.clientWidth || 640)), H = 260, L = 44, R = 16, T = 10, B = 28;
  const plats = Object.keys(s.lines);
  const max = Math.max(1, ...plats.flatMap((p) => s.lines[p]));
  const nice = Math.ceil(max / 100) * 100;
  const x = (i) => L + (i * (W - L - R)) / Math.max(1, s.dates.length - 1);
  const y = (v) => T + (H - T - B) * (1 - v / nice);
  const grid = [0, .5, 1].map((f) => `<line x1="${L}" x2="${W - R}" y1="${y(nice * f)}" y2="${y(nice * f)}" stroke="#E1E9E4"/><text x="${L - 8}" y="${y(nice * f) + 4}" text-anchor="end">${num(nice * f)}</text>`).join("");
  const ticks = s.dates.map((d, i) => ((i % 7 === 0 && s.dates.length - 1 - i > 3) || i === s.dates.length - 1 ? `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${dShort(d)}</text>` : "")).join("");
  const lines = plats.map((p) => `<polyline fill="none" stroke="${SERIES_COLORS[p]}" stroke-width="${p === "Blinkit" ? 2.6 : 2}" stroke-linejoin="round" points="${s.lines[p].map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}"/>`).join("");
  el.innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Units sold per day by platform, last 30 days">${grid}${ticks}${lines}</svg>
    <div class="legend">${plats.map((p) => `<span><i style="background:${SERIES_COLORS[p]}"></i>${esc(p)}</span>`).join("")}</div>`;
}

// ------------------------------------------------------------ ask
let QUESTIONS = [];
function askPanel(host) {
  host.innerHTML = `<form class="ask-form" role="search">${icon("search")}<label class="sr-only" for="q-${host.dataset.ask}">Ask a question</label>
      <input id="q-${host.dataset.ask}" autocomplete="off" placeholder="Ask about your sales, stock or POs"><button class="btn" type="submit">Ask</button></form>
    <div class="chips">${QUESTIONS.map((q) => `<button class="chip ${/empty shelf|out of stock/i.test(q) && /\bads\b/i.test(q) ? "hot" : ""}" type="button" aria-pressed="false" data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>
    <div class="answer" hidden></div>`;
  $("form", host).addEventListener("submit", (e) => { e.preventDefault(); const v = $("input", host).value.trim(); if (v) answer(host, match(v), v); });
  $$(".chip", host).forEach((b) => b.addEventListener("click", () => { $("input", host).value = b.dataset.q; answer(host, b.dataset.q); }));
}

function match(text) {
  const t = text.toLowerCase();
  const words = t.split(/\W+/).filter((w) => w.length > 2);
  let best = null, score = 0;
  for (const q of QUESTIONS) {
    const ql = q.toLowerCase();
    const s = words.filter((w) => ql.includes(w)).length;
    if (s > score) { best = q; score = s; }
  }
  return score ? best : null;
}

async function answer(host, q, typed) {
  const box = $(".answer", host);
  box.hidden = false;
  $$(".chip", host).forEach((c) => c.setAttribute("aria-pressed", c.dataset.q === q));
  if (!q) {
    box.innerHTML = `<div class="answer-text">In this demo I answer the six questions above. In the full version you can type “${esc(typed)}” and the assistant turns it into a query against your data.</div>`;
    return;
  }
  box.innerHTML = `<div class="sk" style="height:26px;width:60%"></div><div class="sk" style="height:120px;margin-top:14px"></div>`;
  const a = await api(`/api/ask?q=${encodeURIComponent(q)}`);
  const nums = a.columns.map((_, i) => a.rows.every((r) => typeof r[i] === "number"));
  const money = a.columns.map((c) => /value|wasted/i.test(c));
  const head = (c, i) => { const t = c.replace(/_/g, " "); return t.charAt(0).toUpperCase() + t.slice(1) + (money[i] ? " (₹)" : ""); };
  box.innerHTML = `${typed && typed !== q ? `<div class="muted" style="font-size:14px;margin-bottom:6px">Closest question: ${esc(q)}</div>` : ""}
    <div class="answer-text">${esc(SHORT(a.text))}</div>
    ${a.rows.length ? `<div class="tbl-wrap"><table><thead><tr>${a.columns.map((c, i) => `<th class="${nums[i] ? "num" : ""}">${esc(head(c, i))}</th>`).join("")}</tr></thead><tbody>${a.rows.slice(0, 12).map((r) => `<tr>${r.map((v, i) => `<td class="${nums[i] ? "num" : ""}">${esc(typeof v === "number" ? (money[i] ? inr(v) : num(v)) : SHORT(String(v)))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : ""}
    <div class="answer-foot"><button class="link-btn" type="button" data-sql>${icon("chev")}Show the query behind this answer</button><span class="muted" style="font-size:14px">Every number above comes from this query, not from AI.</span></div>
    <pre class="sql" hidden>${esc(a.sql)}</pre>`;
  $("[data-sql]", box).addEventListener("click", (e) => {
    const pre = $(".sql", box);
    pre.hidden = !pre.hidden;
    e.currentTarget.innerHTML = `${icon("chev")}${pre.hidden ? "Show" : "Hide"} the query behind this answer`;
  });
}

// ------------------------------------------------------------ fetch
function renderFetchSide() {
  const s = STATE;
  const files = s.files;
  $("#files-panel").hidden = !files.length;
  $("#files-table").innerHTML = `<thead><tr><th>File</th><th>Platform</th><th class="num">Rows</th><th>Latest</th><th>Check</th></tr></thead><tbody>` +
    files.map((f) => `<tr><td>${esc(f.file)}</td><td>${esc(f.platform)}</td><td class="num">${num(f.rows)}</td><td>${f.latest ? dShort(f.latest) : ""}</td><td>${!f.ok ? `<span class="pill p-red">Rejected</span><div class="muted" style="font-size:13.5px;margin-top:4px">${esc(f.error)}</div>`
      : (f.notes || []).length ? `<span class="pill p-amb">${icon("check")} OK, see notes</span>${f.notes.map((n) => `<div class="muted" style="font-size:13.5px;margin-top:4px">${esc(n)}</div>`).join("")}`
      : `<span class="pill p-grn">${icon("check")} OK</span>`}</td></tr>`).join("") + "</tbody>";
  $("#fetch-log").innerHTML = s.fetch_log.length ? s.fetch_log.map((r) => `${esc(r.time)}: ${esc(r.dates)}, ${r.ok} of ${r.of} portals OK`).join("<br>") : "No runs yet.";
  $("#f-broken").checked = s.broken;
  const next = new Date(d8(s.data_to).getTime() + 86400000);
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const def = iso(next) > s.last_available ? s.last_available : iso(next);
  for (const id of ["#f-from", "#f-to"]) {
    const el = $(id);
    el.min = s.first_date; el.max = s.last_available;
    if (!el.dataset.touched) el.value = def;
  }
  if (!$("#f-portals").children.length) {
    $("#f-portals").innerHTML = s.platforms.map((p) => `<label class="check"><input type="checkbox" value="${esc(p)}" checked><span>${esc(p)}</span></label>`).join("");
  }
}

let fetching = false;
function startFetch(e) {
  e.preventDefault();
  if (fetching) return;
  const from = $("#f-from").value, to = $("#f-to").value;
  const portals = $$("#f-portals input:checked").map((i) => i.value);
  if (!portals.length) { toast("Pick at least one portal."); return; }
  if (from > to) { toast("The start date is after the end date."); return; }
  fetching = true;
  const go = $("#f-go");
  go.disabled = true;
  go.innerHTML = `${icon("play")}Fetching…`;
  $("#run-explain").hidden = true;
  $("#run-result").innerHTML = "";
  $("#run-title").textContent = `Fetching ${dShort(from)}${from !== to ? ` to ${dShort(to)}` : ""}`;
  $("#run-sub").textContent = `${portals.length} portal${portals.length > 1 ? "s" : ""}`;
  const list = $("#run-list");
  list.hidden = false;
  list.innerHTML = portals.map((p, i) => `<li class="run ${i === 0 ? "busy" : ""}" data-portal="${esc(p)}"><span class="status-dot"></span><span class="name">${esc(p)}</span><span class="step">${i === 0 ? "Starting" : "Waiting"}</span><span class="muted secs"></span></li>`).join("");
  const src = new EventSource(`/api/fetch?start=${from}&end=${to}&portals=${encodeURIComponent(portals.join(","))}&show=${$("#f-show").checked ? 1 : 0}`);
  src.onmessage = async (m) => {
    const ev = JSON.parse(m.data);
    if (ev.done) {
      src.close();
      const bad = ev.checked.filter((c) => !c.ok);
      for (const c of ev.checked) {
        const row = $(`.run[data-portal="${CSS.escape(c.portal)}"]`, list);
        if (row && !c.ok) { row.className = "run bad"; $(".status-dot", row).innerHTML = icon("x"); $(".step", row).textContent = `Downloaded, but rejected: ${c.error}`; }
        else if (row) $(".step", row).textContent = `Downloaded and checked, ${num(c.rows)} rows`;
      }
      const okN = ev.checked.length - bad.length;
      $("#run-result").innerHTML = `<div class="result-banner ${bad.length ? "mixed" : "ok"}">${icon(bad.length ? "x" : "check")}<span>${okN} of ${ev.of} portals fetched and checked${bad.length ? `. ${bad.map((b) => esc(b.portal)).join(", ")} kept out, the rest went through.` : "."}</span><a class="btn small" href="#today">See today ${icon("arrow")}</a></div>`;
      fetching = false;
      go.disabled = false;
      go.innerHTML = `${icon("play")}Fetch again`;
      changeReason = "since before the fetch";
      await refresh();
      const n = STATE.alerts.length;
      toast(`Data in through ${dShort(STATE.data_to)}. <b>${n} alert${n === 1 ? "" : "s"}</b> need${n === 1 ? "s" : ""} action. <a href="#today">See today</a>`, 6000);
      return;
    }
    const row = $(`.run[data-portal="${CSS.escape(ev.portal)}"]`, list);
    if (!row) return;
    if ("ok" in ev) {
      row.className = "run " + (ev.ok ? "ok" : "bad");
      $(".status-dot", row).innerHTML = icon(ev.ok ? "check" : "x");
      $(".step", row).textContent = ev.ok ? "Downloaded, checking…" : ev.error;
      $(".secs", row).textContent = ev.seconds ? `${ev.seconds}s` : "";
      const next = row.nextElementSibling;
      if (next) { next.className = "run busy"; $(".step", next).textContent = "Starting"; }
    } else {
      row.className = "run busy";
      $(".step", row).textContent = ev.step;
    }
  };
  src.onerror = () => {
    src.close();
    if (!fetching) return;
    fetching = false;
    go.disabled = false;
    go.innerHTML = `${icon("play")}Fetch now`;
    $("#run-result").innerHTML = `<div class="result-banner mixed">${icon("x")}<span>The robot stopped before finishing. Check the terminal running server.py, then fetch again.</span></div>`;
  };
}

// ------------------------------------------------------------ grow
let GROW = null;
let whatifTimer;
async function loadGrow() {
  if (GROW && GROW._leak === lastLeak) return;
  $("#facts").innerHTML = `<div class="sk" style="height:60px;grid-column:1/-1"></div>`;
  GROW = await api("/api/grow");
  GROW._leak = lastLeak;
  const s = GROW.stats;
  const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(Math.round(v));
  $("#facts").innerHTML = [
    [`${sign(s.top2)}%`, "sales in the top 2 search results, against an item's normal day", "pos"],
    [`${sign(s.discount10)}%`, "units from a 10% discount, before what the discount costs you", "pos"],
    [`${s.ads1000.toFixed(1)} places`, "up the search results for ₹1,000 a day of ads, on average", ""],
    [`${sign(s.dip)}%`, "sales for 5 days after a stockout, while the item climbs back", "neg"],
  ].map(([v, l, c]) => `<div class="fact"><div class="v ${c}">${v}</div><div class="l">${l}</div></div>`).join("");
  rankChart($("#rank-chart"), GROW.curve);
  $("#moves").innerHTML = `<thead><tr><th>Product</th><th>Where</th><th>Move</th><th>Search</th><th>Units a day</th><th class="num">Extra profit a day</th><th>Stock</th><th></th></tr></thead><tbody>` +
    GROW.opportunities.map((o, i) => `<tr><td><b>${esc(SHORT(o.product))}</b></td><td>${esc(o.platform)} · ${esc(o.city)}</td><td>${esc(o.move)}</td><td>${esc(o["search position"])}</td><td>${esc(o["units/day"])}</td>
      <td class="num" style="font-weight:800;color:${o["extra profit/day"] >= 0 ? "var(--ok-ink)" : "var(--chili-ink)"}">${o["extra profit/day"] >= 0 ? "+" : "−"}${inr(Math.abs(o["extra profit/day"]))}</td>
      <td>${o.stock === "OK" ? `<span class="pill p-grn">OK</span>` : `<span class="pill p-amb">Restock first</span>`}</td><td><button class="btn small ghost" data-try="${i}">Try it</button></td></tr>`).join("") + "</tbody>";
  $("#truth").innerHTML = `<thead><tr><th>Effect</th><th class="num">Planted</th><th class="num">The model found</th></tr></thead><tbody>${GROW.truth.map((t) => `<tr><td>${esc(t.effect)}</td><td class="num">${(+t.planted).toFixed(2)}</td><td class="num"><b>${(+t.found).toFixed(2)}</b></td></tr>`).join("")}</tbody>`;
  $("#w-prod").innerHTML = GROW.products.map((p) => `<option value="${esc(p.code)}">${esc(SHORT(p.name))}</option>`).join("");
  $("#w-plat").innerHTML = GROW.platforms.map((p) => `<option>${esc(p)}</option>`).join("");
  $("#w-city").innerHTML = GROW.cities.map((c) => `<option>${esc(c)}</option>`).join("");
  if (GROW.default) loadMove(GROW.default.key, GROW.default.discount, GROW.default.spend);
}

function rankChart(el, curve) {
  const W = 460, H = 280, L = 8, R = 8, T = 30, B = 34;
  const max = 160;
  const bw = (W - L - R) / curve.length;
  const y = (v) => T + (H - T - B) * (1 - v / max);
  const bars = curve.map((c, i) => {
    const x = L + i * bw + bw * 0.16, w = bw * 0.68, v = c["sales index"];
    const top = i === 0;
    return `<rect x="${x}" y="${y(v)}" width="${w}" height="${y(0) - y(v)}" rx="5" fill="${top ? "#2F7D5B" : "#A9C6B5"}"/>
      <text x="${x + w / 2}" y="${y(v) - 8}" text-anchor="middle" style="font-size:16px;font-weight:800;fill:#17352B">${v}</text>
      <text x="${x + w / 2}" y="${H - 10}" text-anchor="middle" style="font-size:14px;font-weight:700">${esc(c["search position"])}</text>`;
  }).join("");
  el.innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Sales index by search position">
    <line x1="${L}" x2="${W - R}" y1="${y(100)}" y2="${y(100)}" stroke="#66756E" stroke-dasharray="5 5"/>
${bars}
    <line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#CFDDD4"/></svg>
    <p class="note">Dashed line: an item's normal day (100). In-stock days only. ${num(curve.reduce((t, c) => t + c.days, 0))} item-days of sample data.</p>`;
}

function loadMove(key, discount, spend) {
  $("#w-prod").value = key[0]; $("#w-plat").value = key[1]; $("#w-city").value = key[2];
  $("#w-disc").value = Math.round(discount * 100); $("#w-spend").value = Math.round(spend / 100) * 100;
  $("#w-cogs").value = ""; $("#w-margin").value = "";
  runWhatif(true);
}

async function runWhatif(resetCosts = false) {
  const body = {
    code: $("#w-prod").value, platform: $("#w-plat").value, city: $("#w-city").value,
    discount: +$("#w-disc").value / 100, spend: +$("#w-spend").value,
    cogs: resetCosts || $("#w-cogs").value === "" ? null : +$("#w-cogs").value,
    margin: resetCosts || $("#w-margin").value === "" ? null : +$("#w-margin").value,
  };
  $("#w-disc-v").textContent = `${$("#w-disc").value}%`;
  $("#w-spend-v").textContent = inr(+$("#w-spend").value);
  const r = await api("/api/whatif", { body });
  if (resetCosts || $("#w-cogs").value === "") $("#w-cogs").value = Math.round(r.defaults.cogs);
  if (resetCosts || $("#w-margin").value === "") $("#w-margin").value = Math.round(r.defaults.margin);
  const out = $("#whatif-out");
  if (r.error) { out.innerHTML = `<div class="warn">${esc(r.error)}</div>`; return; }
  const b = r.before, a = r.after;
  const d = (v, f = num, pre = "") => `${v >= 0 ? "+" : "−"}${pre}${f(Math.abs(v))}`;
  const cell = (k, v, delta, good, hero = false) => `<div class="out-cell ${hero ? "hero" : ""}"><div class="k">${k}</div><div class="v">${v}</div><div class="d ${good === null ? "" : good ? "pos" : "neg"}">${delta}</div></div>`;
  const dr = b.rank - a.rank, du = a.units - b.units, dv = a.revenue - b.revenue, dp = a.profit - b.profit;
  const w0 = r.waterfall_before, w1 = r.waterfall_after;
  const wfRows = [
    ["MRP", w0.mrp, w1.mrp, "base"], ["Discount", -w0.discount, -w1.discount, "cut"], ["Platform margin", -w0.platform_cut, -w1.platform_cut, "cut"],
    ["Cost to make", -w0.cogs, -w1.cogs, "cut"], ["Freight", -w0.logistics, -w1.logistics, "cut"],
  ];
  const scale = (v) => (100 * v) / w1.mrp;
  let run = w1.mrp;
  const bars = wfRows.map(([k, v0, v1, kind]) => {
    let left, width, color;
    if (kind === "base") { left = 0; width = scale(v1); color = "#17352B"; }
    else { run += v1; left = scale(run); width = scale(-v1); color = k === "Discount" ? "#F2B33D" : k === "Platform margin" ? "#E0482B" : "#8A9A92"; }
    return `<div class="wf-row"><div>${k}${k === "Platform margin" ? ` (${Math.round(w1.platform_margin_pct)}%)` : ""}</div><div class="bar"><i style="left:${left}%;width:${Math.max(0, width)}%;background:${color}"></i></div><div class="v now">${inr(v0)}</div><div class="v">${inr(v1)}</div></div>`;
  }).join("");
  const profitBar = `<div class="wf-row total"><div>Profit per pack</div><div class="bar"><i style="left:0;width:${Math.max(0, scale(w1.profit))}%;background:${w1.profit >= 0 ? "#2F7D5B" : "#E0482B"}"></i></div><div class="v now">${inr(w0.profit)}</div><div class="v" style="color:${w1.profit >= 0 ? "var(--ok-ink)" : "var(--chili-ink)"}">${inr(w1.profit)}</div></div>`;
  const be = w1.break_even_roas;
  const worth = [];
  worth.push(be ? `Ads pay for themselves only if every ₹1 of ads brings <b>₹${be.toFixed(1)}</b> of sales (break-even).` : `<b class="bad">At these terms every pack loses money.</b>`);
  if (r.incremental_roas !== null && r.incremental_roas !== undefined && be) {
    const ok = r.incremental_roas >= be;
    worth.push(`The extra ads bring about <b class="${ok ? "good" : "bad"}">₹${r.incremental_roas.toFixed(1)}</b> per ₹1, ${ok ? "above" : "below"} break-even.`);
  }
  worth.push(`Shelf stock lasts <b>${r.shelf_days === null ? "∞" : r.shelf_days.toFixed(1)} days</b> at the new rate${r.shelf_days !== null && r.shelf_days < 3 ? `: <b class="bad">restock before pushing</b>` : ""}.`);
  if (r.extra_units_14d > 0 && r.plan_suggestion) worth.push(`Adds about <b>${num(r.extra_units_14d)} units</b> over 14 days. Production plan for ${esc(SHORT(r.product))}: <i>${esc(r.plan_suggestion)}</i>.`);
  out.innerHTML = `<div class="outcome">
      ${cell("Search position", `#${Math.round(a.rank)}`, Math.abs(dr) < 0.05 ? `now #${Math.round(b.rank)}` : `${dr > 0 ? "up" : "down"} ${Math.abs(dr).toFixed(1)} from #${Math.round(b.rank)}`, Math.abs(dr) < 0.05 ? null : dr > 0)}
      ${cell("Units a day", num(a.units), `${d(du)} vs ${num(b.units)} now`, Math.abs(du) < 0.5 ? null : du > 0)}
      ${cell("Sales a day", inr(a.revenue), d(dv, inr), Math.abs(dv) < 1 ? null : dv > 0)}
      ${cell("Profit a day, after ads", inr(a.profit), `${d(dp, inr)} a day`, Math.abs(dp) < 1 ? null : dp > 0, true)}
    </div>
    <div class="wf"><div class="wf-row wf-head"><div>One pack</div><div></div><div class="v now" style="color:var(--muted)">Now</div><div class="v" style="color:var(--muted)">After</div></div>${bars}${profitBar}</div>
    <ul class="worth">${worth.map((w) => `<li>${w}</li>`).join("")}</ul>`;
}

// ------------------------------------------------------------ refresh + events
async function refresh() {
  STATE = await api("/api/state");
  renderState();
  await loadToday();
  if (location.hash === "#grow") { GROW = null; loadGrow(); } else GROW = null;
}

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button, [data-copy]");
  if (!t) return;
  if (t.dataset.act === "pause") {
    t.classList.add("is-loading");
    await api("/api/pause-ads", { body: { code: t.dataset.code, platform: t.dataset.plat, city: t.dataset.city } });
    toast("Logged for your ads team. The demo doesn't touch Blinkit.");
    await refresh();
  } else if (t.dataset.act === "po") {
    t.classList.add("is-loading");
    await api("/api/po", { body: { po_id: t.dataset.po, status: t.dataset.status } });
    changeReason = `after the ${t.dataset.po} update`;
    toast(`PO ${esc(t.dataset.po)}: ${esc(t.dataset.status.toLowerCase())}. Alerts updated.`);
    await refresh();
  } else if (t.dataset.act === "copy") {
    await navigator.clipboard.writeText(t.dataset.text).catch(() => {});
    toast("Copied. Paste it into WhatsApp.");
  } else if (t.dataset.copy === "message") {
    await navigator.clipboard.writeText(SHORT(STATE.message)).catch(() => {});
    toast("Morning message copied.");
  } else if (t.dataset.city !== undefined && t.closest("#city-seg")) {
    city = t.dataset.city;
    $$("#city-seg button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.city === city));
    loadToday();
  } else if (t.dataset.type && t.closest("#type-seg")) {
    alertFilter = t.dataset.type;
    renderAlerts();
  } else if (t.dataset.try !== undefined) {
    const o = GROW.opportunities[+t.dataset.try];
    loadMove(o.key, o.discount, o.spend);
    $("#w-prod").scrollIntoView({ behavior: "smooth", block: "center" });
  }
});

document.addEventListener("change", async (e) => {
  const t = e.target;
  if (t.matches("#po-table select")) {
    await api("/api/po", { body: { po_id: t.dataset.po, status: t.value } });
    changeReason = `after the ${t.dataset.po} update`;
    toast(`PO ${esc(t.dataset.po)} set to ${esc(t.value.toLowerCase())}. Alerts updated.`);
    await refresh();
  } else if (t.id === "min-shelf") {
    await api("/api/settings", { body: { min_shelf: +t.value } });
    await refresh();
  } else if (t.id === "f-broken") {
    await api("/api/broken", { body: { on: t.checked } });
  } else if (t.id === "f-from" || t.id === "f-to") {
    t.dataset.touched = "1";
  } else if (["w-prod", "w-plat", "w-city"].includes(t.id)) {
    runWhatif(true);
  } else if (["w-cogs", "w-margin"].includes(t.id)) {
    runWhatif();
  } else if (t.id === "file-in") {
    await uploadFiles(t.files);
    t.value = "";
  }
});

document.addEventListener("input", (e) => {
  if (e.target.id === "w-disc" || e.target.id === "w-spend") {
    clearTimeout(whatifTimer);
    $("#w-disc-v").textContent = `${$("#w-disc").value}%`;
    $("#w-spend-v").textContent = inr(+$("#w-spend").value);
    whatifTimer = setTimeout(() => runWhatif(), 120);
  }
});

async function uploadFiles(files) {
  for (const f of files) {
    await fetch(`/api/upload?name=${encodeURIComponent(f.name)}`, { method: "POST", body: await f.arrayBuffer() });
  }
  toast(`${files.length} file${files.length > 1 ? "s" : ""} added and checked.`);
  await refresh();
}

function initDrop() {
  const d = $("#drop");
  ["dragenter", "dragover"].forEach((ev) => d.addEventListener(ev, (e) => { e.preventDefault(); d.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => d.addEventListener(ev, () => d.classList.remove("over")));
  d.addEventListener("drop", (e) => { e.preventDefault(); uploadFiles(e.dataTransfer.files); });
}

async function init() {
  $("#fetch-form").addEventListener("submit", startFetch);
  $("#clear-files").addEventListener("click", async () => { await api("/api/clear-files", { method: "POST" }); await refresh(); });
  $("#reset").addEventListener("click", async () => {
    await api("/api/reset", { method: "POST" });
    lastLeak = null; GROW = null; alertFilter = "All";
    $("#run-list").hidden = true; $("#run-explain").hidden = false; $("#run-result").innerHTML = "";
    $("#run-title").textContent = "What the robot does for each portal"; $("#run-sub").textContent = "";
    $("#f-go").innerHTML = `${icon("play")}Fetch now`;
    $$("#f-from, #f-to").forEach((el) => delete el.dataset.touched);
    $("#leak-delta").hidden = true;
    await refresh();
    toast("Demo reset to before the fetch.");
  });
  initDrop();
  QUESTIONS = await api("/api/questions");
  $$("[data-ask]").forEach(askPanel);
  route();
  await refresh();
}
init();
