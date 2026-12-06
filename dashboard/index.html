<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Flight Deal Watcher</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%23257de0' d='M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5z'/%3E%3C/svg%3E">
<style>
/* Dashboard for deal_watcher.py. Reads ../status.json and ../history/prices-*.csv
   from the same GitHub Pages site, so it updates after every run. No external
   scripts, fonts or trackers. */
:root {
  color-scheme: light;
  --page: #f9f9f9;
  --surface: #ffffff;
  --ink: #191919;
  --ink-2: #666666;
  --grid: #e7e7e7;
  --axis: #c2c2c2;
  --border: rgba(11, 11, 11, 0.10);
  --series: #257de0;
  --series-wash: rgba(37, 125, 224, 0.10);
  --deal-zone: rgba(10, 172, 35, 0.08);
  --good: #0aac23;
  --good-ink: #006c10;
  --warning: #fbb315;
  --warning-ink: #8a5a00;
  --critical: #dc3c3d;
  --critical-ink: #b42526;
  --chip: #f1f1f1;
  --drop-bg: #e3f0fd;
  --drop-ink: #1a5fae;
  --low-bg: #ece8fb;
  --low-ink: #5b46b8;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #0b0b0b;
    --surface: #191919;
    --ink: #efefef;
    --ink-2: #9c9c9c;
    --grid: #303030;
    --axis: #474747;
    --border: rgba(255, 255, 255, 0.10);
    --series: #338ced;
    --series-wash: rgba(51, 140, 237, 0.14);
    --deal-zone: rgba(10, 172, 35, 0.12);
    --good: #0aac23;
    --good-ink: #53c556;
    --warning: #fbb315;
    --warning-ink: #fbb315;
    --critical: #dc3c3d;
    --critical-ink: #f07a7b;
    --chip: #262626;
    --drop-bg: #13283d;
    --drop-ink: #7cc0ff;
    --low-bg: #241d40;
    --low-ink: #b9a8ff;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0b0b0b;
  --surface: #191919;
  --ink: #efefef;
  --ink-2: #9c9c9c;
  --grid: #303030;
  --axis: #474747;
  --border: rgba(255, 255, 255, 0.10);
  --series: #338ced;
  --series-wash: rgba(51, 140, 237, 0.14);
  --deal-zone: rgba(10, 172, 35, 0.12);
  --good: #0aac23;
  --good-ink: #53c556;
  --warning: #fbb315;
  --warning-ink: #fbb315;
  --critical: #dc3c3d;
  --critical-ink: #f07a7b;
  --chip: #262626;
  --drop-bg: #13283d;
  --drop-ink: #7cc0ff;
  --low-bg: #241d40;
  --low-ink: #b9a8ff;
}

* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0;
  background: var(--page);
  color: var(--ink);
  font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
}
.wrap { max-width: 1120px; margin: 0 auto; padding: 20px 16px 48px; }
header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 16px; margin-bottom: 16px; }
h1 { font-size: 22px; margin: 0; font-weight: 650; }
.sub { color: var(--ink-2); font-size: 13px; }
h2 { font-size: 17px; margin: 32px 0 4px; font-weight: 650; }
h2 + .sub { margin: 0 0 12px; }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}
.muted { color: var(--ink-2); }
.num { font-variant-numeric: tabular-nums; }
a { color: var(--series); }
button, select {
  font: inherit; color: var(--ink); background: var(--surface);
  border: 1px solid var(--border); border-radius: 8px; padding: 6px 10px;
}
button { cursor: pointer; }
.notice { padding: 12px 14px; margin: 12px 0; font-size: 14px; }

/* Health */
.health { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
@media (max-width: 680px) { .health { grid-template-columns: 1fr 1fr; } .health .tile:nth-child(3) { grid-column: 1 / -1; } }
@media (max-width: 340px) { .health { grid-template-columns: 1fr; } }
details.schedule { margin-top: 10px; }
details.schedule summary { padding: 10px 14px; font-size: 13px; color: var(--ink-2); cursor: pointer; }
details.schedule summary:hover { color: var(--ink); }
details.schedule table { font-size: 13px; }
details.schedule th, details.schedule td { padding: 6px 14px; }
details.schedule td.muted { white-space: nowrap; }
details.schedule .note { padding: 8px 14px; border-top: 1px solid var(--grid); }
@media (max-width: 680px) {
  /* The schedule stays a table on phones (fare tables turn into cards); "Runs" is dropped to fit. */
  details.schedule table { display: table; } details.schedule thead { display: table-header-group; }
  details.schedule tbody { display: table-row-group; } details.schedule tr { display: table-row; padding: 0; }
  details.schedule td, details.schedule th { display: table-cell; padding: 6px 10px; border-bottom: 1px solid var(--grid); }
  details.schedule .runs { display: none; }
}
.tile { padding: 12px 14px; min-width: 0; }
.tile .label { font-size: 13px; color: var(--ink-2); }
.tile .value { font-size: 22px; font-weight: 600; margin-top: 2px; overflow-wrap: anywhere; }
.tile .value .of { font-size: 13px; font-weight: 400; color: var(--ink-2); margin-left: 6px; }
.tile .detail { font-size: 13px; color: var(--ink-2); margin-top: 2px; }
.meter { height: 6px; border-radius: 3px; background: var(--grid); margin-top: 8px; overflow: hidden; }
.meter > span { display: block; height: 100%; border-radius: 3px; background: var(--series); }
.badge { display: inline-flex; align-items: center; gap: 5px; font-size: 13px; font-weight: 600; white-space: nowrap; }
.badge .dot { width: 8px; height: 8px; border-radius: 50%; flex: none; }
.badge.good { color: var(--good-ink); } .badge.good .dot { background: var(--good); }
.badge.warning { color: var(--warning-ink); } .badge.warning .dot { background: var(--warning); }
.badge.critical { color: var(--critical-ink); } .badge.critical .dot { background: var(--critical); }
.badge.neutral { color: var(--ink-2); } .badge.neutral .dot { background: var(--axis); }
.checks { list-style: none; margin: 6px 0 0; padding: 0; font-size: 13px; }
.checks li { display: flex; justify-content: space-between; gap: 8px; padding: 2px 0; }
.errors { margin: 10px 0 0; padding: 10px 14px; font-size: 13px; }
.errors ul { margin: 6px 0 0; padding-left: 18px; }
.errors li { overflow-wrap: anywhere; }

/* Filters */
.filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 0 0 10px; }
.filters label { font-size: 13px; color: var(--ink-2); }
.filters .filter { display: inline-flex; align-items: center; gap: 8px; }

/* Fare tables */
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--grid); vertical-align: top; }
th { font-size: 12px; font-weight: 600; color: var(--ink-2); white-space: nowrap; }
th .sort { all: unset; cursor: pointer; display: inline-flex; gap: 4px; align-items: center; border-radius: 4px; }
th .sort:hover { color: var(--ink); }
th .sort:focus-visible { outline: 2px solid var(--series); outline-offset: 2px; }
th[aria-sort] .sort { color: var(--ink); }
/* The arrow hangs outside the heading text, so centered headings line up with their numbers. */
th .sort { position: relative; }
th .arrow { font-size: 10px; position: absolute; left: 100%; margin-left: 4px; }
tbody tr:last-child td { border-bottom: 0; }
td.r, th.r { text-align: center; }
.city { font-weight: 600; }
.small { font-size: 12px; color: var(--ink-2); }
tr.deal td:first-child { box-shadow: inset 3px 0 0 var(--good); }
tr.close td:first-child { box-shadow: inset 3px 0 0 var(--warning); }
.more { padding: 8px 12px; border-top: 1px solid var(--grid); }

@media (max-width: 680px) {
  /* Tables become one card per destination on phones. */
  table, thead, tbody, tr, td { display: block; }
  thead { display: none; }
  tr { padding: 10px 14px; border-bottom: 1px solid var(--grid); display: grid;
       grid-template-columns: 1fr auto; gap: 4px 12px;
       grid-template-areas: "dest fare" "status vs" "trip x4" "trip link"; }
  tbody tr:last-child { border-bottom: 0; }
  td { border: 0; padding: 0; }
  td.r { text-align: right; }
  td[data-k="dest"] { grid-area: dest; }
  td[data-k="fare"] { grid-area: fare; }
  td[data-k="status"] { grid-area: status; }
  td[data-k="trip"] { grid-area: trip; }
  td[data-k="x4"] { grid-area: x4; }
  td[data-k="vs"] { grid-area: vs; }
  td[data-k="vs"] > div { display: inline; }
  td[data-k="vs"] > div + div::before { content: " · "; }
  td[data-k="link"] { grid-area: link; }
  td[data-k="status"], td[data-k="trip"], td[data-k="x4"], td[data-k="vs"] { font-size: 13px; }
  td[data-k="x4"]::before { content: attr(data-mult) " "; color: var(--ink-2); }
  td[data-k="link"] { text-align: right; }
  tr.deal, tr.close { box-shadow: inset 3px 0 0 var(--good); }
  tr.close { box-shadow: inset 3px 0 0 var(--warning); }
  tr.deal td:first-child, tr.close td:first-child { box-shadow: none; }
}

/* Charts */
.multiples { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; }
.panel { padding: 12px 12px 6px; min-width: 0; }
.panel h3 { font-size: 14px; margin: 0; font-weight: 600; }
.panel .small { margin-bottom: 4px; }
.chart { position: relative; }
.chart svg { display: block; width: 100%; height: auto; overflow: visible; }
.chart text { font: 11px system-ui, -apple-system, "Segoe UI", sans-serif; fill: var(--ink-2); font-variant-numeric: tabular-nums; }
.chart .grid { stroke: var(--grid); stroke-width: 1; }
.chart .axis { stroke: var(--axis); stroke-width: 1; }
.chart .ceiling { stroke: var(--good); stroke-width: 1.5; }
.chart .zone { fill: var(--deal-zone); }
.chart .line { fill: none; stroke: var(--series); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.chart .area { fill: var(--series-wash); }
.chart .pt { fill: var(--series); stroke: var(--surface); stroke-width: 2; }
.chart .cross { stroke: var(--ink-2); stroke-width: 1; }
.chart .hit { fill: transparent; }
.tip {
  position: absolute; pointer-events: none; z-index: 2;
  background: var(--surface); border: 1px solid var(--border); border-radius: 8px;
  box-shadow: 0 4px 14px rgba(0,0,0,0.12); padding: 7px 10px; font-size: 12px;
  white-space: nowrap; display: none;
}
.tip strong { font-size: 14px; display: block; }
.big-chart { padding: 14px 14px 8px; }
.empty { padding: 18px 14px; color: var(--ink-2); font-size: 14px; }
ul.alerts { list-style: none; margin: 0; padding: 4px 0; }
ul.alerts li { padding: 8px 14px; border-top: 1px solid var(--grid); }
ul.alerts li:first-child { border-top: 0; }
ul.alerts a { color: inherit; }
.star { all: unset; cursor: pointer; color: var(--ink-2); margin-right: 6px; font-size: 15px; line-height: 1; }
.star.on { color: #e0a100; }
.star:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; border-radius: 3px; }
.pill { display: inline-block; font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 10px; line-height: 16px; margin-top: 4px; white-space: nowrap; }
.pill.drop { background: var(--drop-bg); color: var(--drop-ink); }
.pill.low { background: var(--low-bg); color: var(--low-ink); }
.vs { font-weight: 600; }
td[data-k="vs"] .small { white-space: nowrap; }
details { margin-top: 10px; }
summary { cursor: pointer; color: var(--ink-2); font-size: 13px; }
details table { margin-top: 6px; font-size: 13px; }
footer { margin-top: 40px; font-size: 12px; color: var(--ink-2); }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Flight Deal Watcher</h1>
    <span class="sub" id="updated">Loading…</span>
    <span style="flex:1"></span>
    <button id="theme" type="button" aria-label="Switch light or dark mode">Theme</button>
  </header>

  <div id="problem" class="card notice" hidden></div>

  <section aria-labelledby="h-health">
    <h2 id="h-health" style="margin-top:8px">Watcher health</h2>
    <div class="health" id="health"></div>
    <div id="schedule"></div>
    <div id="errors"></div>
  </section>

  <section aria-labelledby="h-alerts">
    <h2 id="h-alerts">Recent alerts</h2>
    <p class="sub">The latest pushes the watcher sent, newest first, even if the fare has since gone up. The price is the checked price with a carry-on when the trip was checked.</p>
    <div class="card" id="alerts"></div>
  </section>

  <section aria-labelledby="h-direct">
    <h2 id="h-direct">Closest to a deal from SLC/PVU</h2>
    <p class="sub">Latest fare for each destination, per person, round trip, carry-on included. Times like “5h 24m out” are the flight out of the cheapest fare, layovers included. The flight back isn’t known until a trip is checked (shown under the trip when it has been) and can have a long layover, so check it before booking. “vs. usual” compares the fare with its median over the last 30 days of our own history (hover for details); “Price drop” means 10% or more below usual, and “Lowest seen” the cheapest in 90 days. Google Flights may open on a slightly pricier option it ranks “best”. Click a column heading, or use Sort by, to change the order.</p>
    <div class="filters">
      <span class="filter"><label for="travelers">Travelers</label>
      <select id="travelers">
        <option value="1">1</option><option value="2">2</option><option value="3">3</option>
        <option value="4">4</option><option value="5">5</option><option value="6">6</option>
        <option value="7">7</option><option value="8">8</option><option value="9">9</option>
      </select></span>
      <span class="filter"><label for="region">Region</label>
      <select id="region"><option value="">All regions</option></select></span>
      <span class="filter"><label for="sort-key">Sort by</label>
      <select id="sort-key">
        <option value="status">Status (closest to a deal)</option>
        <option value="dest">Destination</option>
        <option value="fare">Per person</option>
        <option value="x4" id="sort-total">Total for 4</option>
        <option value="vs">vs. usual (biggest drop first)</option>
        <option value="trip">Trip dates</option>
        <option value="discount">Discount vs usual price</option>
      </select>
      </span>
      <button id="sort-dir" type="button" aria-label="Reverse the sort order">↑ Closest first</button>
    </div>
    <div class="card table-wrap" id="direct"></div>
  </section>

  <section aria-labelledby="h-regions">
    <h2 id="h-regions">Cheapest fare per day, by region</h2>
    <p class="sub">Each panel has its own price scale. The green line is the region's ceiling; anything in the shaded band below it would alert. * marks a price that includes an estimate.</p>
    <div class="multiples" id="multiples"></div>
    <details id="region-table"><summary>Show as a table</summary></details>
  </section>

  <section aria-labelledby="h-dest">
    <h2 id="h-dest">One destination over time</h2>
    <div class="filters">
      <label for="dest">Destination</label>
      <select id="dest"></select>
    </div>
    <div class="card big-chart">
      <div id="dest-sub" class="small"></div>
      <div id="dest-chart"></div>
      <details id="dest-table"><summary>Show as a table</summary></details>
    </div>
  </section>

  <footer>
    Prices come from Google Flights through SerpAPI and are what the watcher saw, not live quotes.
    Data: <a href="../status.json">status.json</a> and the files in <code>history/</code>.
  </footer>
</div>

<script>
"use strict";
const CLOSE_PCT = 0.15;          // within 15% of the ceiling counts as "close"
const FRESH_HOURS = 72;          // fares older than this (vs the newest data) drop off the tables
const DIRECT_ROWS = 25;          // rows shown before "Show all"
const UTAH = "America/Denver";
const REGION_ORDER = ["Hawaii", "West", "Central US", "Eastern US", "Florida & Gulf", "Alaska & territories",
                      "Mexico beaches", "Caribbean & Central America", "Near international", "Europe & South America", "Long haul", "Not watched"];
// "Not watched": places abroad that aren't warm beaches. Logged, never alerted, hidden unless picked.
const NOT_WATCHED = "Not watched";

// ---------- small helpers (all text goes in with textContent) ----------
function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v; else if (k === "text") n.textContent = v; else n.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) n.append(k);
  return n;
}
function svgEl(tag, attrs) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
  return n;
}
const money = v => "$" + Math.round(v).toLocaleString("en-US");
// A price "includes an estimate" when the search couldn't price the carry-on itself
// (bag_fee > 0).
const isEstimate = r => r.bag > 0;
const priceText = r => money(r.total) + (isEstimate(r) ? "*" : "");
const fmtDay = d => new Date(d + "T12:00:00").toLocaleDateString("en-US", { month: "short", day: "numeric" });
const fmtTrip = (a, b) => `${fmtDay(a)} – ${fmtDay(b)}`;
function utahDay(iso) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: UTAH, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(iso));
}
function utahTime(iso) {
  return new Date(iso).toLocaleString("en-US", { timeZone: UTAH, weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}
function ago(iso) {
  const mins = Math.round((Date.now() - new Date(iso)) / 60000);
  if (mins < 60) return `${Math.max(mins, 0)} min ago`;
  const h = Math.round(mins / 60);
  if (h < 48) return `${h} hour${h === 1 ? "" : "s"} ago`;
  return `${Math.round(h / 24)} days ago`;
}
function badge(kind, text) {
  return el("span", { class: `badge ${kind}` }, el("span", { class: "dot", "aria-hidden": "true" }), text);
}
function flightsLink(r, travelers = 1, from = "SLC") {
  // Google Flights reads the number of travelers and the airport from the search text.
  const airport = from === "PVU" ? "PVU" : "SLC";
  const who = `${travelers} adult${travelers === 1 ? "" : "s"}`;
  const q = `Flights to ${r.airport || r.city} from ${airport} on ${r.start_date} through ${r.end_date} for ${who}`;
  return "https://www.google.com/travel/flights?hl=en&gl=us&curr=USD&q=" + encodeURIComponent(q);
}

// ---------- CSV ----------
function parseCSV(text) {
  const rows = []; let row = [], field = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; }
      else field += c;
    } else if (c === '"') q = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); field = "";
      if (row.length > 1 || row[0] !== "") rows.push(row);
      row = [];
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); rows.push(row); }
  const [head, ...body] = rows;
  return body.map(r => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ""])));
}

// ---------- data loading ----------
async function getJSON(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.json();
}
async function getText(url) {
  const r = await fetch(url, { cache: "no-store" });
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.text();
}
// Only the last few months are loaded, so the page stays quick on a phone as history grows
// (about 500 KB a month). The full history stays in the repo.
const HISTORY_MONTHS = 3;
function guessHistoryFiles() {
  // Used until the first status.json exists: this month and the two before it.
  const out = [], d = new Date();
  for (let i = 0; i < HISTORY_MONTHS; i++) {
    const m = new Date(d.getFullYear(), d.getMonth() - i, 1);
    out.push(`history/prices-${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}.csv`);
  }
  return out;
}
async function load() {
  let status = null;
  try { status = await getJSON("../status.json"); } catch (e) { /* not created yet */ }
  const files = (status?.history_files?.length ? [...status.history_files].sort() : guessHistoryFiles()).slice(-HISTORY_MONTHS);
  const texts = await Promise.all(files.map(f => getText("../" + f).catch(() => "")));
  const rows = [];
  for (const t of texts) if (t.trim()) rows.push(...parseCSV(t));
  for (const r of rows) {
    r.total = Number(r.total_price); r.ceil = Number(r.ceiling);
    r.bag = Number(r.bag_fee) || 0; r.base = Number(r.base_price);
    r.day = utahDay(r.observed_at);
    r.key = `${r.scan}|${r.city}|${r.country}`;
  }
  return { status, rows: rows.filter(r => Number.isFinite(r.total) && Number.isFinite(r.ceil)) };
}
function regionOf(r, status) {
  return status?.regions?.[r.key] || "Other";
}

// ---------- health ----------
// cron-job.org starts a scan at these Utah times (it follows daylight time). If you change the
// times there, change them here too.
const RUN_TIMES = ["09:17", "19:17"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const utahHM = new Intl.DateTimeFormat("en-US", { timeZone: UTAH, hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
function utahInstant(day, hm) {
  // The moment a Utah clock shows `day hm` (Mountain Standard or Daylight time).
  for (const off of ["-07:00", "-06:00"]) {
    const t = new Date(`${day}T${hm}:00${off}`);
    if (utahDay(t.toISOString()) === day && utahHM.format(t) === hm) return t;
  }
  return new Date(`${day}T${hm}:00-07:00`);
}
const addDays = (day, n) => new Date(Date.parse(day + "T12:00:00Z") + n * 864e5).toISOString().slice(0, 10);
const weekday = day => WEEKDAYS[new Date(day + "T12:00:00Z").getUTCDay()];
// The coming scheduled runs, soonest first.
function upcomingRuns(days = 40) {
  const now = Date.now(), today = utahDay(new Date().toISOString()), out = [];
  for (let i = 0; i < days; i++) {
    const day = addDays(today, i);
    RUN_TIMES.forEach((hm, n) => { const t = utahInstant(day, hm); if (+t > now) out.push({ t, day, hm, first: n === 0 }); });
  }
  return out;
}
function nextRun() { return upcomingRuns(3)[0]?.t || null; }
// Whether a search (from status.schedule) runs on a given scheduled run.
function runsOn(cfg, run) {
  if (!cfg) return false;
  if (cfg.from && run.day < cfg.from) return false;
  const days = cfg.daily_from && run.day >= cfg.daily_from ? WEEKDAYS : cfg.days || [];
  if (!days.includes(weekday(run.day))) return false;
  if (cfg.evenings) return Number(run.hm.slice(0, 2)) >= 15;
  if (cfg.once) return run.first;
  return true;
}
function whenText(t) {
  const day = utahDay(t.toISOString()), today = utahDay(new Date().toISOString());
  const time = t.toLocaleTimeString("en-US", { timeZone: UTAH, hour: "numeric", minute: "2-digit" });
  if (day === today) return `${Number(utahHM.format(t).slice(0, 2)) >= 17 ? "tonight" : "today"} ${time}`;
  if (day === addDays(today, 1)) return `tomorrow ${time}`;
  if (day <= addDays(today, 6)) return `${weekday(day)} ${time}`;
  return `${weekday(day)}, ${fmtDay(day)}`;
}
function runsText(cfg) {
  const d = cfg.days || [];
  const list = d.length === 7 ? (cfg.evenings ? "Every evening" : "Every run")
    : d.length === 1 ? { Mon: "Mondays", Tue: "Tuesdays", Wed: "Wednesdays", Thu: "Thursdays", Fri: "Fridays", Sat: "Saturdays", Sun: "Sundays" }[d[0]] : d.join(", ") + (cfg.evenings ? " evenings" : "");
  const extra = [cfg.daily_from && d.length < 7 ? `daily from ${fmtDay(cfg.daily_from)}` : null,
                 cfg.from && cfg.from > utahDay(new Date().toISOString()) ? `from ${fmtDay(cfg.from)}` : null].filter(Boolean);
  return extra.length ? `${list} (${extra.join(", ")})` : list;
}
const SEARCH_NAMES = { "general": "Everywhere", "SLC-Hawaii": "Hawaii", "Month": "One month", "Mexico": "Mexico", "Deals": "Deals (trial)", "Caribbean": "Caribbean", "Alaska": "Alaska" };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function searchBadge(v) {
  if (v.status === "ok") return badge(v.carry_on === "estimated" ? "warning" : "good",
    `OK · ${v.results}${v.month ? ` · ${MONTHS[v.month - 1]}` : ""}${v.carry_on === "estimated" ? " · fees est.*" : ""}`);
  if (v.status === "empty") return badge(v.runs_in_a_row >= 3 ? "critical" : "warning", `No results · ${v.runs_in_a_row} run${v.runs_in_a_row === 1 ? "" : "s"}`);
  if (v.status === "failed") return badge("critical", "Failed");
  return badge("neutral", { skipped: "Ran earlier today", "off-day": "Not a scan day", starts: "Not started", evenings: "Not this run" }[v.status] || "Not run");
}
// Used until the watcher writes its own schedule to status.json (it does from Dec 5, 2026).
const DEFAULT_SCHEDULE = {
  "general": { days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] },
  "SLC-Hawaii": { days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] },
  "Month": { days: ["Tue", "Wed", "Thu"], daily_from: "2026-12-27", evenings: true },
  "Deals": { days: ["Mon", "Wed", "Fri"], once: true, trial: true },
  "Mexico": { days: ["Mon", "Wed", "Fri"], from: "2026-12-27", once: true },
  "Caribbean": { days: ["Tue"], from: "2026-12-27", once: true },
  "Alaska": { days: ["Thu"], from: "2026-12-27", once: true },
};
const isProblem = v => v.status === "failed" || v.status === "empty";
function renderHealth(status) {
  const box = document.getElementById("health");
  box.replaceChildren();
  document.getElementById("schedule").replaceChildren();
  if (!status) {
    box.append(el("div", { class: "card tile" },
      el("div", { class: "label", text: "Status" }),
      el("div", { class: "value", text: "No status yet" }),
      el("div", { class: "detail", text: "It appears after the first run with the status file update." })));
    return;
  }
  const runs = upcomingRuns();
  // Last run
  const hours = (Date.now() - new Date(status.last_run)) / 3.6e6;
  const runKind = hours < 14 ? "good" : hours < 26 ? "warning" : "critical";
  const runText = { good: "On schedule", warning: "Running late", critical: "Overdue" }[runKind];
  const lastShort = new Date(status.last_run).toLocaleString("en-US", { timeZone: UTAH, weekday: "short", hour: "numeric", minute: "2-digit" });
  box.append(el("div", { class: "card tile" },
    el("div", { class: "label", text: "Last run" }),
    el("div", { class: "value", text: ago(status.last_run) }),
    el("div", { class: "detail" }, badge(runKind, runText), ` · ${lastShort}`),
    el("div", { class: "detail", text: runs[0] ? `Next: ${whenText(runs[0].t)}` : "" })));

  // Credits (deal checks are part of the same credit budget)
  const left = status.credits_left;
  const credKind = left == null ? "neutral" : left <= 0 || status.out_of_credits ? "critical" : left < 20 ? "critical" : left < 50 ? "warning" : "good";
  const meter = el("div", { class: "meter", "aria-hidden": "true" }, el("span"));
  const perMonth = status.plan?.searches_per_month || 250;  // 250 = the free plan, if the account didn't say
  const renews = status.plan?.renews;
  meter.firstChild.style.width = `${Math.max(0, Math.min(100, ((left ?? 0) / perMonth) * 100))}%`;
  box.append(el("div", { class: "card tile" },
    el("div", { class: "label", text: "SerpAPI credits" }),
    el("div", { class: "value" }, left == null ? "Unknown" : String(left),
      left == null ? null : el("span", { class: "of", text: `of ${perMonth} / mo` })),
    meter,
    el("div", { class: "detail" }, badge(credKind, status.out_of_credits ? "Searches paused" :
      { good: "Plenty", warning: "Getting low", critical: "Low", neutral: "Not checked" }[credKind]),
      `${renews ? ` · resets ${fmtDay(renews)}` : ""}${credKind === "good" || left == null ? "" : ` · about ${Math.round(Math.max(left, 0) / 4.5)} days at 4–5 a day`}`),
    el("div", { class: "detail", text: `Deal checks: ${status.deal_checks_used ?? 0} of ${status.deal_check_budget ?? 30} used` })));

  // Searches: a summary, with the full schedule below it
  const s = status.searches || {}, sched = status.schedule || DEFAULT_SCHEDULE;
  const feeds = Object.entries(status.feeds || {}).map(([name, f]) => ({ name: `${name} feed`, problem: f.status !== "ok",
    critical: f.runs_in_a_row >= 6, badge: f.status === "ok" ? badge("good", "OK")
      : badge(f.runs_in_a_row >= 6 ? "critical" : "warning", `Failing · ${f.runs_in_a_row} run${f.runs_in_a_row === 1 ? "" : "s"}`) }));
  const keys = Object.keys(SEARCH_NAMES).filter(k => k in s || k in sched);
  const ran = keys.filter(k => ["ok", "failed", "empty"].includes(s[k]?.status));
  const problems = [...ran.filter(k => isProblem(s[k])).map(k => ({ name: SEARCH_NAMES[k], critical: s[k].status === "failed" || s[k].runs_in_a_row >= 3,
                      what: s[k].status === "failed" ? "failed" : "had no results" })),
                    ...feeds.filter(f => f.problem).map(f => ({ ...f, what: "is failing" }))];
  const okCount = ran.length + feeds.length - problems.length, total = ran.length + feeds.length;
  const fares = ran.reduce((n, k) => n + (Number(s[k].results) || 0), 0);
  const nextKeys = runs[0] ? keys.filter(k => runsOn(sched[k], runs[0])) : [];
  const word = n => (problems.length === 1 ? "problem" : "problems");
  const summary = status.out_of_credits ? badge("critical", "Paused: out of credits")
    : problems.length ? badge(problems.some(p => p.critical) ? "critical" : "warning",
        `${problems[0].name} ${problems[0].what}${problems.length > 1 ? ` +${problems.length - 1} more` : ""}`)
    : badge("good", `${okCount} of ${total} ran`);
  box.append(el("div", { class: "card tile" },
    el("div", { class: "label", text: "Searches" }),
    el("div", { class: "value", text: status.out_of_credits ? "Paused" : problems.length ? `${problems.length} ${word()}` : "All OK" }),
    el("div", { class: "detail" }, summary, problems.length ? ` · ${okCount} of ${total} ran` : ` · ${fares} fares`),
    el("div", { class: "detail", text: status.out_of_credits ? "Searches resume when credits renew"
      : nextKeys.length ? `Next run: ${nextKeys.map(k => SEARCH_NAMES[k].replace(" (trial)", "")).join(", ")} · ${nextKeys.length} credit${nextKeys.length === 1 ? "" : "s"}` : "" })));

  // The schedule: closed unless something is wrong (or you left it open)
  const table = el("table");
  table.append(el("thead", {}, el("tr", {}, el("th", { text: "Search" }), el("th", { text: "Last run" }),
    el("th", { class: "runs", text: "Runs" }), el("th", { text: "Next" }))));
  const body = el("tbody");
  for (const k of keys) {
    const next = runs.find(r => runsOn(sched[k], r));
    body.append(el("tr", {}, el("td", { text: SEARCH_NAMES[k] }), el("td", {}, searchBadge(s[k] || { status: sched[k]?.from > utahDay(new Date().toISOString()) ? "starts" : "missing" })),
      el("td", { class: "muted runs", text: sched[k] ? runsText(sched[k]) : "" }),
      el("td", { class: "muted", text: next ? whenText(next.t).replace(/^./, c => c.toUpperCase()) : "—" })));
  }
  for (const f of feeds) {
    body.append(el("tr", {}, el("td", { text: f.name }), el("td", {}, f.badge), el("td", { class: "muted runs", text: "Every run" }),
      el("td", { class: "muted", text: runs[0] ? whenText(runs[0].t).replace(/^./, c => c.toUpperCase()) : "—" })));
  }
  table.append(body);
  let open = false;
  try { open = localStorage.getItem("scheduleOpen") === "1"; } catch (e) {}
  const details = el("details", { class: "card schedule" }, el("summary", { text: "Search schedule" }), el("div", { class: "table-wrap" }, table));
  if (status.carry_on_estimated_until) {
    details.append(el("div", { class: "note small",
      text: `* Carry-on pricing isn't working for the everywhere search, so it uses estimated fees until ${fmtDay(status.carry_on_estimated_until)}.` }));
  }
  details.open = open || problems.length > 0;
  details.addEventListener("toggle", () => { try { localStorage.setItem("scheduleOpen", details.open ? "1" : "0"); } catch (e) {} });
  document.getElementById("schedule").append(details);

  const errBox = document.getElementById("errors");
  errBox.replaceChildren();
  if (status.errors?.length) {
    const ul = el("ul");
    for (const e of status.errors) ul.append(el("li", { text: e }));
    errBox.append(el("div", { class: "card errors" }, badge("critical", `${status.errors.length} error${status.errors.length === 1 ? "" : "s"} last run`), ul));
  }
}

// ---------- fare tables ----------
function latestPerDestination(rows, scan) {
  const mine = rows.filter(r => r.scan === scan);
  if (!mine.length) return [];
  const newest = Math.max(...mine.map(r => +new Date(r.observed_at)));
  const best = new Map();
  for (const r of mine) {
    if (newest - new Date(r.observed_at) > FRESH_HOURS * 3.6e6) continue;
    const cur = best.get(r.key);
    // Latest observation wins; within one run, the cheaper fare.
    if (!cur || r.observed_at > cur.observed_at || (r.observed_at === cur.observed_at && r.total < cur.total)) best.set(r.key, r);
  }
  return [...best.values()].sort((a, b) => a.total / a.ceil - b.total / b.ceil);
}
function fmtDuration(mins) {
  const m = Number(mins);
  if (!Number.isFinite(m) || m <= 0) return "";
  return `${Math.floor(m / 60)}h ${String(Math.round(m % 60)).padStart(2, "0")}m`;
}
function tripDetail(r) {
  // Google's travel time is for the flight OUT only, layovers included (checked against the
  // actual flights); the flight back isn't known unless the trip was deal-checked.
  const stops = r.stops === "0" ? " · nonstop" : r.stops ? ` · ${r.stops} stop${r.stops === "1" ? "" : "s"}` : "";
  const time = fmtDuration(r.flight_duration_min);
  // Much slower than the fastest flight out seen for this destination: likely a long layover.
  const fastest = FASTEST_OUT[r.key], mins = Number(r.flight_duration_min);
  const slow = fastest && mins - fastest > SLOW_EXTRA_MIN
    ? ` · ~${Math.round((mins - fastest) / 60)}h slower than its fastest (${fmtDuration(fastest)}), likely a long layover` : "";
  return `${r.airline}${stops}${time ? ` · ${time} out` : ""}${slow}`;
}
const SLOW_EXTRA_MIN = 240;
// Older rows have no departure airport: tell it from the airline, as the watcher now does
// (Allegiant and Breeze fly only from PVU, American from both, every other airline from SLC).
function airportFromAirline(r, status) {
  if (!r.airline) return "";
  const map = status?.pvu_airlines || { allegiant: "PVU", breeze: "PVU", american: "SLC/PVU" };
  const names = r.airline.toLowerCase().split(/,\s*(?:and\s+)?|\s+and\s+/).map(x => x.trim()).filter(Boolean);
  if (!names.length || names.includes("multiple airlines")) return "";
  const labels = new Set(names.map(n => Object.entries(map).find(([k]) => n.startsWith(k))?.[1] || "SLC"));
  return labels.size === 1 && !labels.has("SLC/PVU") ? [...labels][0] : "";
}
let FASTEST_OUT = {};
// Deal checks (status.json) are keyed "SLC/PVU|City|start|end", like the watcher's deal keys.
function checkFor(r, status) {
  return status?.deal_checks?.[`SLC/PVU|${r.city}|${r.start_date}|${r.end_date}`] || null;
}
function clock(text) {
  const m = /(\d{2}):(\d{2})$/.exec(String(text || ""));
  if (!m) return "?";
  const h = Number(m[1]);
  return `${h % 12 || 12}:${m[2]} ${h < 12 ? "AM" : "PM"}`;
}
function legText(t) {
  if (!t) return "";
  const stops = t.layovers?.length
    ? `${t.layovers.length} stop (${t.layovers.map(([a, d]) => `${fmtDuration(d)} in ${a}`).join(", ")})`
    : "nonstop";
  const total = fmtDuration(t.total_min);
  return `${t.from} ${clock(t.depart)} → ${t.to} ${clock(t.arrive)} · ${stops}${total ? ` · ${total}` : ""}`;
}
function checkLines(c, status) {
  if (!c || !c.out) return [];
  const lines = [];
  if (c.cheapest && c.price != null) {
    // The cheapest outbound had a long or overnight layover; the trip below avoids it.
    lines.push(el("div", { class: "small", text: `Cheapest ${money(c.cheapest.price)} with a carry-on, flight out ${legText(c.cheapest.out)} (${fmtDay(c.checked_at.slice(0, 10))}).` }));
    lines.push(el("div", { class: "small", text: `Without layovers over ${(status?.deal_check_max_layover_min ?? 240) / 60} hours: ${money(c.price)}:` }));
  } else {
    lines.push(el("div", { class: "small", text: `Checked ${c.price != null ? money(c.price) : ""} with a carry-on (${fmtDay(c.checked_at.slice(0, 10))}):` }));
  }
  lines.push(el("div", { class: "small", text: `Out: ${legText(c.out)}` }));
  if (c.back) lines.push(el("div", { class: "small", text: `Back: ${legText(c.back)}` }));
  if (c.bags_note) lines.push(el("div", { class: "small", text: `Bags: ${c.bags_note}` }));
  const fares = (c.fares || []).filter(f => f.price != null);
  if (fares.length) lines.push(el("div", { class: "small",
    text: "Fares: " + fares.map(f => `${f.title || f.seller} ${money(f.price)}${f.bags?.length ? ` (${f.bags.join(", ")})` : ""}`).join("; ") }));
  return lines;
}
function statusCell(r, status) {
  const gap = r.total - r.ceil;
  const bargain = status?.exceptional_discount_pct ?? 65;
  if (gap > 0 && Number(r.discount_pct) >= bargain) return badge("good", `Bargain · ${r.discount_pct}% off`);
  if (gap === 0) return badge("good", "Deal · at the ceiling");
  if (gap < 0) return badge("good", `Deal · ${money(-gap)} under`);
  if (gap <= r.ceil * CLOSE_PCT) return badge("warning", `Close · ${money(gap)} over`);
  return el("span", { class: "muted", text: `${money(gap)} over` });
}
// Sort keys for the fare tables. Ties fall back to "closest to a deal", then destination.
const SORTS = {
  dest: r => r.city.toLowerCase(),
  fare: r => r.total,
  x4: r => r.total,
  ceiling: r => r.ceil,
  vs: r => vsInfo(r)?.pct ?? Infinity,  // biggest drop first; no usual price yet goes last
  status: r => r.total / r.ceil,
  trip: r => r.start_date,
  discount: r => -(Number(r.discount_pct) || 0),  // biggest discount first
};
// Favorites (a star on each row) stay at the top of the table. Kept in this browser only.
let FAVORITES = new Set();
try { FAVORITES = new Set(JSON.parse(localStorage.getItem("favorites") || "[]")); } catch (e) {}
function toggleFavorite(key) {
  FAVORITES.has(key) ? FAVORITES.delete(key) : FAVORITES.add(key);
  try { localStorage.setItem("favorites", JSON.stringify([...FAVORITES])); } catch (e) {}
}
// A destination's usual price and lowest price, from our own history (not Google's):
// usual = median of its cheapest fare per day over the last USUAL_DAYS days (needs USUAL_MIN_DAYS days of data);
// lowest = cheapest over the last LOW_DAYS days (the badge needs LOW_MIN_DAYS days of data).
// Badges: "Lowest seen" at or below that low and LOW_BADGE_PCT% under usual; otherwise "Price drop" at DROP_PCT%.
const USUAL_DAYS = 30, USUAL_MIN_DAYS = 7, LOW_DAYS = 90, LOW_MIN_DAYS = 14, DROP_PCT = 10, LOW_BADGE_PCT = 5;
let USUAL = {};
const dayNum = d => Date.parse(d + "T12:00:00Z") / 86400000;
function computeUsual(rows) {
  const byKey = new Map();
  let latest = "";
  for (const r of rows) {
    if (!byKey.has(r.key)) byKey.set(r.key, new Map());
    const days = byKey.get(r.key);
    if (!days.has(r.day) || r.total < days.get(r.day)) days.set(r.day, r.total);
    if (r.day > latest) latest = r.day;
  }
  const today = dayNum(latest), out = {};
  for (const [key, days] of byKey) {
    const recent = [], window = [];
    for (const [d, v] of days) {
      const age = today - dayNum(d);
      if (age < USUAL_DAYS) recent.push(v);
      if (age < LOW_DAYS) window.push([d, v]);
    }
    if (recent.length < USUAL_MIN_DAYS) continue;
    recent.sort((a, b) => a - b);
    const n = recent.length;
    const median = n % 2 ? recent[(n - 1) / 2] : Math.round((recent[n / 2 - 1] + recent[n / 2]) / 2);
    const [lowDay, low] = window.reduce((m, x) => (x[1] < m[1] || (x[1] === m[1] && x[0] < m[0]) ? x : m));
    out[key] = { median, days: n, low, lowDay, lowDays: window.length };
  }
  return out;
}
// The fare compared with its usual price. Deals fares use Google's usual price when we have none of our own.
function vsInfo(r) {
  const u = USUAL[r.key];
  if (u) return { pct: Math.round((r.total / u.median - 1) * 100), usual: u.median, u };
  if (Number(r.usual_price) > 0) return { pct: Math.round((r.total / Number(r.usual_price) - 1) * 100), usual: Number(r.usual_price), google: true };
  return null;
}
const signedPct = p => (p === 0 ? "±0%" : `${p > 0 ? "+" : "−"}${Math.abs(p)}%`);
function vsCell(r) {
  const v = vsInfo(r);
  if (!v) return el("td", { class: "r num", "data-k": "vs", title: `Not enough history yet (needs ${USUAL_MIN_DAYS} days)` }, el("div", { class: "small", text: "—" }));
  const title = v.google ? `Google's usual price for this trip: ${money(v.usual)}`
    : `Usual ${money(v.usual)}: median of ${v.u.days} days in the last ${USUAL_DAYS}. Lowest in ${LOW_DAYS} days: ${money(v.u.low)} on ${fmtDay(v.u.lowDay)}.`;
  return el("td", { class: "r num", "data-k": "vs", title },
    el("div", { class: "vs", text: signedPct(v.pct) }),
    el("div", { class: "small", text: `${v.google ? "Google usual" : "usual"} ${money(v.usual)}` }));
}
function priceBadge(r) {
  const v = vsInfo(r);
  if (!v) return null;
  if (v.u && v.u.lowDays >= LOW_MIN_DAYS && r.total <= v.u.low && v.pct <= -LOW_BADGE_PCT)
    return el("div", {}, el("span", { class: "pill low", text: "★ Lowest seen" }));
  if (v.pct <= -DROP_PCT) return el("div", {}, el("span", { class: "pill drop", text: "↓ Price drop" }));
  return null;
}
function sortList(list, sort) {
  if (!sort) return list;
  const key = SORTS[sort.key] || SORTS.status;
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  const fav = r => (FAVORITES.has(r.key) ? 0 : 1);
  return [...list].sort((a, b) => fav(a) - fav(b) || sort.dir * cmp(key(a), key(b)) || cmp(SORTS.status(a), SORTS.status(b)) || cmp(a.city, b.city));
}
function starButton(r, boxId, sort) {
  const on = FAVORITES.has(r.key);
  const b = el("button", { type: "button", class: `star${on ? " on" : ""}`, "aria-pressed": on ? "true" : "false",
                           title: on ? "Remove from favorites" : "Add to favorites", text: on ? "★" : "☆" });
  b.addEventListener("click", () => { toggleFavorite(r.key); sort?.onFavorite ? sort.onFavorite() : null; });
  return b;
}
function renderTable(boxId, list, family, status, limit, sort) {
  const box = document.getElementById(boxId);
  box.replaceChildren();
  if (!list.length) { box.append(el("div", { class: "empty", text: "No recent fares yet." })); return; }
  list = sortList(list, sort);
  const table = el("table");
  const head = el("tr");
  const cols = [["dest", "Destination"], ["fare", "Per person", "r"], ["vs", "vs. usual", "r"], ["x4", `×${family} ${family === 1 ? "Traveler" : "Travelers"}`, "r"],
                ["status", "Status"], ["trip", "Trip"], [null, ""]];
  for (const [key, t, cls] of cols) {
    const active = sort && key && sort.key === key;
    const th = el("th", { class: cls, scope: "col", "aria-sort": active ? (sort.dir > 0 ? "ascending" : "descending") : null });
    if (sort && key) {
      const btn = el("button", { class: "sort", type: "button", title: `Sort by ${t}` }, t,
        el("span", { class: "arrow", "aria-hidden": "true", text: active ? (sort.dir > 0 ? "▲" : "▼") : "" }));
      btn.addEventListener("click", () => sort.onChange(key));
      th.append(btn);
    } else th.textContent = t;
    head.append(th);
  }
  table.append(el("thead", {}, head));
  const body = el("tbody");
  const shown = limit ? list.slice(0, limit) : list;
  for (const r of shown) {
    const gap = r.total - r.ceil;
    const isBargain = gap > 0 && Number(r.discount_pct) >= (status?.exceptional_discount_pct ?? 65);
    const tr = el("tr", { class: gap <= 0 || isBargain ? "deal" : gap <= r.ceil * CLOSE_PCT ? "close" : null });
    const check = checkFor(r, status);
    const from = check?.out?.from || r.departure_airport || airportFromAirline(r, status) || "SLC/PVU";
    const route = r.airport ? `${from} - ${r.airport}` : from;
    const place = [route, r.country !== "United States" ? r.country : null, regionOf(r, status)].filter(Boolean).join(" · ");
    tr.append(
      el("td", { "data-k": "dest" }, el("div", { class: "city" }, starButton(r, boxId, sort), r.city), el("div", { class: "small", text: place })),
      el("td", { class: "r num", "data-k": "fare" }, el("div", { class: "city", text: priceText(r) }),
        r.bag ? el("div", { class: "small", text: `incl. est. ${money(r.bag)} bag` }) : null,
        priceBadge(r)),
      vsCell(r),
      el("td", { class: "r num", "data-k": "x4", "data-mult": `×${family} ${family === 1 ? "Traveler" : "Travelers"}`, text: money(r.total * family) }),
      el("td", { "data-k": "status" }, el("div", {}, statusCell(r, status)), el("div", { class: "small num", text: `ceiling ${money(r.ceil)}` })),
      el("td", { "data-k": "trip" }, el("div", { text: fmtTrip(r.start_date, r.end_date) }),
        el("div", { class: "small", text: tripDetail(r) }),
        ...checkLines(checkFor(r, status), status)),
      el("td", { "data-k": "link" }, el("a", { href: flightsLink(r, family, from), target: "_blank", rel: "noopener noreferrer", text: "Search" })));
    body.append(tr);
  }
  table.append(body);
  box.append(table);
  if (shown.some(isEstimate)) {
    box.append(el("div", { class: "more small", text: "* Includes an estimated carry-on fee: the search couldn't price the carry-on itself, so the watcher added its typical fee for that airline." }));
  }
  if (limit && list.length > limit) {
    const btn = el("button", { type: "button", text: `Show all ${list.length}` });
    btn.addEventListener("click", () => (sort?.onShowAll ? sort.onShowAll() : renderTable(boxId, list, family, status, 0, sort)));
    box.append(el("div", { class: "more" }, btn));
  }
}

// ---------- line chart (one series + ceiling) ----------
function lineChart(container, points, ceiling, opts = {}) {
  container.replaceChildren();
  container.classList.add("chart");
  if (!points.length) { container.append(el("div", { class: "empty", text: "No data yet." })); return; }
  const W = opts.width || 320, H = opts.height || 150;
  const m = { l: 44, r: 12, t: 10, b: 22 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const vals = points.map(p => p.v).concat([ceiling]);
  let lo = Math.min(...vals), hi = Math.max(...vals);
  const pad = Math.max((hi - lo) * 0.12, 10);
  lo = Math.max(0, lo - pad); hi = hi + pad;
  const step = niceStep((hi - lo) / 3);
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const t0 = +new Date(points[0].d + "T12:00:00"), t1 = +new Date(points[points.length - 1].d + "T12:00:00");
  const span = Math.max(t1 - t0, 1);
  const x = d => m.l + (points.length === 1 ? iw / 2 : ((+new Date(d + "T12:00:00") - t0) / span) * iw);
  const y = v => m.t + ih - ((v - lo) / (hi - lo)) * ih;

  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": opts.label || "Price over time" });
  for (let v = lo; v <= hi + 0.001; v += step) {
    svg.append(svgEl("line", { class: "grid", x1: m.l, x2: W - m.r, y1: y(v), y2: y(v) }));
    const t = svgEl("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }); t.textContent = money(v); svg.append(t);
  }
  svg.append(svgEl("rect", { class: "zone", x: m.l, y: y(ceiling), width: iw, height: Math.max(0, m.t + ih - y(ceiling)) }));
  svg.append(svgEl("line", { class: "ceiling", x1: m.l, x2: W - m.r, y1: y(ceiling), y2: y(ceiling) }));
  svg.append(svgEl("line", { class: "axis", x1: m.l, x2: W - m.r, y1: m.t + ih, y2: m.t + ih }));
  // first and last date on the x-axis
  const xl = [points[0]]; if (points.length > 1) xl.push(points[points.length - 1]);
  xl.forEach((p, i) => {
    const t = svgEl("text", { x: x(p.d), y: H - 6, "text-anchor": points.length === 1 ? "middle" : i === 0 ? "start" : "end" });
    t.textContent = fmtDay(p.d); svg.append(t);
  });
  if (points.length > 1) {
    const d = points.map((p, i) => `${i ? "L" : "M"}${x(p.d).toFixed(1)},${y(p.v).toFixed(1)}`).join("");
    svg.append(svgEl("path", { class: "area", d: `${d}L${x(points[points.length - 1].d)},${m.t + ih}L${x(points[0].d)},${m.t + ih}Z` }));
    svg.append(svgEl("path", { class: "line", d }));
  }
  const last = points[points.length - 1];
  svg.append(svgEl("circle", { class: "pt", cx: x(last.d), cy: y(last.v), r: 4.5 }));
  const lastLabel = svgEl("text", { x: Math.min(x(last.d), W - m.r), y: y(last.v) - 9, "text-anchor": "end" });
  lastLabel.textContent = money(last.v) + (last.est ? "*" : ""); lastLabel.style.fill = "var(--ink)"; svg.append(lastLabel);

  // hover: crosshair snaps to the nearest day
  const cross = svgEl("line", { class: "cross", y1: m.t, y2: m.t + ih, visibility: "hidden" });
  const dot = svgEl("circle", { class: "pt", r: 4.5, visibility: "hidden" });
  svg.append(cross, dot);
  const hit = svgEl("rect", { class: "hit", x: m.l, y: 0, width: iw, height: H, tabindex: 0 });
  svg.append(hit);
  container.append(svg);
  const tip = el("div", { class: "tip" });
  container.append(tip);
  let idx = points.length - 1;
  function show(i) {
    idx = Math.max(0, Math.min(points.length - 1, i));
    const p = points[idx];
    cross.setAttribute("x1", x(p.d)); cross.setAttribute("x2", x(p.d)); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", x(p.d)); dot.setAttribute("cy", y(p.v)); dot.setAttribute("visibility", "visible");
    const diff = Math.round(p.v - ceiling);
    tip.replaceChildren(el("strong", { text: money(p.v) + (p.est ? "*" : "") }), fmtDay(p.d) + (p.note ? ` · ${p.note}` : ""),
      p.est ? el("div", { class: "small", text: "* includes an estimate" }) : null,
      el("div", { class: "small", text: diff === 0 ? "At the ceiling (would alert)" : diff < 0 ? `${money(-diff)} under ceiling` : `${money(diff)} over ceiling` }));
    tip.style.display = "block";
    const box = svg.getBoundingClientRect(), scale = box.width / W;
    const px = x(p.d) * scale, tw = tip.offsetWidth;
    tip.style.left = `${Math.max(0, Math.min(box.width - tw, px - tw / 2))}px`;
    tip.style.top = `${Math.max(0, y(p.v) * scale - tip.offsetHeight - 12)}px`;
  }
  function hide() { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); tip.style.display = "none"; }
  hit.addEventListener("pointermove", e => {
    const box = svg.getBoundingClientRect(), sx = (e.clientX - box.left) * (W / box.width);
    let best = 0, bd = Infinity;
    points.forEach((p, i) => { const dd = Math.abs(x(p.d) - sx); if (dd < bd) { bd = dd; best = i; } });
    show(best);
  });
  hit.addEventListener("pointerleave", hide);
  hit.addEventListener("focus", () => show(idx));
  hit.addEventListener("blur", hide);
  hit.addEventListener("keydown", e => {
    if (e.key === "ArrowLeft") { show(idx - 1); e.preventDefault(); }
    if (e.key === "ArrowRight") { show(idx + 1); e.preventDefault(); }
  });
}
function niceStep(raw) {
  const p = Math.pow(10, Math.floor(Math.log10(Math.max(raw, 1))));
  for (const k of [1, 2, 2.5, 5, 10]) if (raw <= k * p) return k * p;
  return 10 * p;
}
function dailyCheapest(rows) {
  const byDay = new Map();
  for (const r of rows) {
    const cur = byDay.get(r.day);
    if (!cur || r.total < cur.v) byDay.set(r.day, { d: r.day, v: r.total, note: r.city, ceil: r.ceil, est: isEstimate(r) });
  }
  return [...byDay.values()].sort((a, b) => a.d.localeCompare(b.d));
}
function dataTable(details, headers, rows) {
  details.querySelectorAll("table").forEach(t => t.remove());
  const t = el("table"), h = el("tr");
  headers.forEach(x => h.append(el("th", { scope: "col", text: x })));
  t.append(el("thead", {}, h));
  const b = el("tbody");
  rows.forEach(r => { const tr = el("tr"); r.forEach(c => tr.append(el("td", { text: c }))); b.append(tr); });
  t.append(b);
  details.append(t);
}

// ---------- page ----------
// Travelers: 1-9 (Google Flights and most airlines book at most 9 people at once).
// Starts at 4 and remembers this browser's choice.
const travelersSel = document.getElementById("travelers");
function initTravelers(fallback) {
  let saved = null;
  try { saved = localStorage.getItem("travelers"); } catch (e) {}
  const n = Number(saved || fallback || 4);
  travelersSel.value = String(n >= 1 && n <= 9 ? Math.round(n) : 4);
}
const ALERT_ROWS = 8;
function renderAlerts(status, showAll = false) {
  const box = document.getElementById("alerts");
  box.replaceChildren();
  const list = status?.recent_alerts || [];
  if (!list.length) { box.append(el("div", { class: "empty", text: "No alerts yet." })); return; }
  const ul = el("ul", { class: "alerts" });
  for (const a of showAll ? list : list.slice(0, ALERT_ROWS)) {
    const text = a.title.replace(/\s*\[[^\]]*\]\s*/g, " ").trim();
    ul.append(el("li", {},
      el("div", { class: "small", text: utahTime(a.sent_at) }),
      a.url ? el("a", { href: a.url, target: "_blank", rel: "noopener noreferrer", text }) : el("span", { text })));
  }
  box.append(ul);
  if (!showAll && list.length > ALERT_ROWS) {
    const btn = el("button", { type: "button", text: `Show all ${list.length}` });
    btn.addEventListener("click", () => renderAlerts(status, true));
    box.append(el("div", { class: "more" }, btn));
  }
}
function render({ status, rows: allRows }) {
  // The hub scan (LAX/SEA/SFO/PHX -> Hawaii) was removed on Dec 5, 2026; its old rows are hidden.
  // One-month searches (source "month-N") are kept for seasonal baselines, not shown as the latest fare.
  const rows = allRows.filter(r => r.scan !== "hub" && !String(r.source || "").startsWith("month-"));
  USUAL = computeUsual(rows);
  renderAlerts(status);
  FASTEST_OUT = {};
  for (const r of rows) {
    const m = Number(r.flight_duration_min);
    if (m > 0 && !(FASTEST_OUT[r.key] <= m)) FASTEST_OUT[r.key] = m;
  }
  if (!travelersSel.dataset.ready) { initTravelers(status?.family_size); travelersSel.dataset.ready = "1"; }
  const family = Number(travelersSel.value) || 4;
  document.getElementById("sort-total").textContent = `Total for ${family}`;
  const newest = rows.reduce((a, r) => (r.observed_at > a ? r.observed_at : a), "");
  document.getElementById("updated").textContent = status
    ? `Last run ${utahTime(status.last_run)} (Utah time)`
    : newest ? `Prices as of ${utahTime(newest)} (Utah time)` : "No data yet";

  renderHealth(status);

  const direct = latestPerDestination(rows, "direct");
  const regions = [...new Set(direct.map(r => regionOf(r, status)))].sort((a, b) => REGION_ORDER.indexOf(a) - REGION_ORDER.indexOf(b));
  const sel = document.getElementById("region");
  const keep = sel.value;
  sel.replaceChildren(el("option", { value: "", text: "All regions" }), ...regions.map(r => el("option", { value: r, text: r })));
  sel.value = regions.includes(keep) ? keep : "";
  const keySel = document.getElementById("sort-key"), dirBtn = document.getElementById("sort-dir");
  const sort = directSort;
  sort.onChange = key => {
    // Clicking the current column reverses it; a new column starts low to high (A to Z, soonest first).
    sort.dir = sort.key === key ? -sort.dir : 1;
    sort.key = key;
    drawDirect();
  };
  sort.onShowAll = () => { sort.showAll = true; drawDirect(); };
  sort.onFavorite = () => drawDirect();
  keySel.onchange = () => { sort.key = keySel.value; sort.dir = 1; drawDirect(); };
  dirBtn.onclick = () => { sort.dir = -sort.dir; drawDirect(); };
  const drawDirect = () => {
    const pick = sel.value;
    const list = pick ? direct.filter(r => regionOf(r, status) === pick)
                      : direct.filter(r => regionOf(r, status) !== NOT_WATCHED);
    keySel.value = sort.key;
    const words = { dest: ["A to Z", "Z to A"], trip: ["Soonest first", "Latest first"],
                    status: ["Closest first", "Farthest first"], discount: ["Biggest first", "Smallest first"] }[sort.key] || ["Low to high", "High to low"];
    dirBtn.textContent = sort.dir > 0 ? `↑ ${words[0]}` : `↓ ${words[1]}`;
    renderTable("direct", list, family, status, pick || sort.showAll ? 0 : DIRECT_ROWS, sort);
  };
  sel.onchange = drawDirect;
  drawDirect();
  travelersSel.onchange = () => {
    try { localStorage.setItem("travelers", travelersSel.value); } catch (e) {}
    render({ status, rows: allRows });
  };

  // Small multiples: one panel per region.
  const multi = document.getElementById("multiples");
  multi.replaceChildren();
  const byRegion = new Map();
  for (const r of rows) {
    const g = regionOf(r, status);
    if (!byRegion.has(g)) byRegion.set(g, []);
    byRegion.get(g).push(r);
  }
  const tableRows = [];
  for (const g of [...byRegion.keys()].filter(g => g !== NOT_WATCHED).sort((a, b) => REGION_ORDER.indexOf(a) - REGION_ORDER.indexOf(b))) {
    const pts = dailyCheapest(byRegion.get(g));
    const ceiling = status?.ceilings?.[g] ?? pts[pts.length - 1].ceil;
    const days = pts.length;
    const panel = el("div", { class: "card panel" },
      el("h3", { text: g }),
      el("div", { class: "small", text: `Ceiling ${money(ceiling)} · ${days} day${days === 1 ? "" : "s"} of data` }));
    const c = el("div");
    panel.append(c);
    multi.append(panel);
    lineChart(c, pts, ceiling, { label: `${g}: cheapest fare per day` });
    for (const p of pts) tableRows.push([g, p.d, money(p.v) + (p.est ? "*" : ""), p.note, money(ceiling)]);
  }
  dataTable(document.getElementById("region-table"), ["Region", "Day", "Cheapest", "Destination", "Ceiling"], tableRows);

  // Destination picker.
  const destSel = document.getElementById("dest");
  const keys = [...new Set(rows.map(r => r.key))];
  const labelOf = k => { const [, city, country] = k.split("|"); return `${city}${country !== "United States" ? `, ${country}` : ""}`; };
  keys.sort((a, b) => labelOf(a).localeCompare(labelOf(b)));
  const keepDest = destSel.value;
  destSel.replaceChildren(...keys.map(k => el("option", { value: k, text: labelOf(k) })));
  const cheapestNow = direct[0]?.key;
  destSel.value = keys.includes(keepDest) ? keepDest : (cheapestNow || keys[0] || "");
  const drawDest = () => {
    const k = destSel.value;
    const mine = rows.filter(r => r.key === k);
    const pts = dailyCheapest(mine).map(p => ({ ...p, note: null }));
    const ceiling = mine.length ? mine[mine.length - 1].ceil : 0;
    const box = document.getElementById("dest-chart");
    document.getElementById("dest-sub").textContent = mine.length
      ? `Cheapest fare seen each day · ceiling ${money(ceiling)} · ${regionOf(mine[0], status)}` : "";
    lineChart(box, pts, ceiling, { width: 720, height: 240, label: `${labelOf(k)}: cheapest fare per day` });
    dataTable(document.getElementById("dest-table"), ["Day", "Cheapest", "Ceiling"], pts.map(p => [p.d, money(p.v) + (p.est ? "*" : ""), money(ceiling)]));
  };
  destSel.onchange = drawDest;
  if (keys.length) drawDest();
}

// ---------- theme toggle (remembered per browser) ----------
(function theme() {
  const root = document.documentElement;
  try { const saved = localStorage.getItem("theme"); if (saved) root.dataset.theme = saved; } catch (e) {}
  document.getElementById("theme").addEventListener("click", () => {
    const dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
  });
})();

let data = null;
const directSort = { key: "status", dir: 1, showAll: false };
load().then(d => {
  data = d;
  if (!d.rows.length && !d.status) {
    const p = document.getElementById("problem");
    p.hidden = false;
    p.textContent = "No price history found yet. It appears after the watcher's first run.";
  }
  render(d);
}).catch(err => {
  const p = document.getElementById("problem");
  p.hidden = false;
  p.textContent = `Couldn't load the data: ${err.message}`;
});
</script>
</body>
</html>
