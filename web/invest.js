/* invest.js — Bonds & Credit ▸ Invest: pick a country, then weigh its government and company bonds side by side on yield,
   duration, rating, payoff history and entry timing (2026-12-23).
   ONE global: window.Invest = { live, mount, PUBLIC_ON, _m }. ES module loaded BEFORE app.js, so TABS can ask live().
   Data: data/invest/{world,corp_US,corp_rest,issues_<ISO2>}.json (pipeline/invest/, docs/INVEST.md). Tables use app.js's own kit
   (sort + ▾ column filters) passed in as `helpers`.
   W.credit (long-run spreads, returns and what holders kept, from the ICE BofA indices) is licensed for internal use only: it comes from
   data/invest/_local.json, asked for on localhost and never published. Every view must read well without it.
   Hash: #tab=invest[&c=US][&v=cmp|gov|corp|when|buy]; no c = World. Choices kept in localStorage: inv-fx, inv-n.
   Screens describe what bonds pay and what happened before; they never tell the reader what to buy.
   Ship switch: PUBLIC_ON (true = on the public site since 2026-12-23; false = localhost only). Colours: CSS variables only. */
import { lineChart } from "./charts.js?v=4";

const PUBLIC_ON = true;
const LOCAL = /^(127\.0\.0\.1|localhost|\[::1\]|::1)$/.test(location.hostname);
const live = () => PUBLIC_ON === true || LOCAL;

/* ---------------------------------------------------------------- bond maths (mirrors pipeline/invest/maths.py; tests compare the two) */
function dirty(c, n, y, f) {
  if (n <= 0) return 100;
  const k = Math.max(1, Math.ceil(n * f - 1e-9)), q = 1 + y / 100 / f;
  let p = 0;
  for (let i = 0; i < k; i++) p += (c / f + (i === k - 1 ? 100 : 0)) / q ** (f * (n - (k - 1 - i) / f));
  return p;
}
/* 12-month return, %: coupons reinvested at today's yield y0, bond repriced at y1 a year on */
function horizon(c, n, y1, y0, f) {
  const k = Math.max(1, Math.ceil(n * f - 1e-9)), q = 1 + y0 / 100 / f;
  let fv = 0;
  for (let i = 0; i < k; i++) { const t = n - (k - 1 - i) / f; if (t <= 1 + 1e-9) fv += (c / f + (i === k - 1 ? 100 : 0)) * q ** (f * (1 - t)); }
  return (fv + (n - 1 > 1e-9 ? dirty(c, n - 1, y1, f) : 0)) / dirty(c, n, y0, f) * 100 - 100;
}
/* rise in yield, bp, that takes the 12-month return to zero */
function cushion(c, n, y, f) {
  if (n <= 1.02 || horizon(c, n, y + 60, y, f) > 0 || horizon(c, n, y, y, f) <= 0) return null;
  let a = 0, b = 60;
  for (let i = 0; i < 50; i++) { const m = (a + b) / 2; if (horizon(c, n, y + m, y, f) > 0) a = m; else b = m; }
  return (a + b) * 50;
}

/* ---------------------------------------------------------------- small helpers */
const fin = v => typeof v === "number" && Number.isFinite(v);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const NA = '<span class="na">—</span>';
const nf = (v, d = 0) => { if (!fin(v)) return "—"; const r = +v.toFixed(d); return (r < 0 ? "−" : "") + Math.abs(r).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }); };
const sg = (v, d = 1) => (fin(v) && +v.toFixed(d) > 0 ? "+" : "") + nf(v, d);
const pc = (v, d = 2) => fin(v) ? nf(v, d) + "%" : "—";
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ord = v => { const n = clamp(Math.round(v), 1, 99), t = n % 100; return n + (t > 10 && t < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th"); };
const pts = (v, d = 1) => !fin(v) ? "—" : nf(Math.abs(v), d) + (Math.abs(+v.toFixed(d)) === 1 ? " point" : " points");
const the = n => /^(United|Netherlands)/.test(n) ? "the " + n : n;
const cap = s => s[0].toUpperCase() + s.slice(1);
const list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
const med = a => { const v = a.filter(fin).sort((x, y) => x - y), m = v.length >> 1; return v.length ? (v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2) : null; };
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const day = s => { if (!s) return "—"; const [y, m, d] = s.split("-").map(Number); return `${d} ${MON[m - 1]} ${y}`; };
const mon = s => { const [y, m] = s.split("-").map(Number); return `${MON[m - 1]} ${y}`; };
const signCls = v => +v.toFixed(1) > 0 ? "pos" : +v.toFixed(1) < 0 ? "neg" : "zero";
const pnl = (v, d = 1) => fin(v) ? `<span class="${signCls(v)}">${sg(v, d)}</span>` : NA;
const LS = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
const hp = () => new URLSearchParams(location.hash.replace(/^#/, ""));
const link = (c, v) => "#tab=invest" + (c ? "&c=" + c : "") + (v ? "&v=" + v : "");
const tint = (p, col = "--accent") => `background:color-mix(in srgb,var(${col}) ${clamp(p, 0, 1) * 34 + 3 | 0}%,transparent)`;
const heat = (v, cap) => fin(v) ? tint(Math.abs(v) / cap, v >= 0 ? "--green" : "--red") : "";
const bar = (v, max, txt, col) => fin(v) ? `<span class="inv-b"><em>${txt}</em><i style="width:${clamp(Math.abs(v) / (max || 1) * 100, 2, 100).toFixed(0)}%${col ? ";background:" + col : ""}"></i></span>` : NA;
const range = p => fin(p) ? `<span class="inv-p"><em>${Math.round(p)}</em><u><i style="left:${clamp(p, 2, 98).toFixed(0)}%"></i></u></span>` : NA;
const chip = (on, attrs, label, tip) => `<button class="chip${on ? " on" : ""}" ${attrs}${tip ? ` title="${esc(tip)}"` : ""}>${label}</button>`;
const tap = (label, body, open) => `<details class="inv-tap"${open ? " open" : ""}><summary>${label}</summary><div>${body}</div></details>`;
const h3 = (t, cnt, tip) => `<h3${tip ? ` title="${esc(tip)}"` : ""}>${t}${cnt ? ` <span class="cnt">${cnt}</span>` : ""}</h3>`;

/* ---------------------------------------------------------------- reference maps */
const ORDER = ["US", "SG", "GB", "DE", "FR", "JP", "IN", "AU", "CN", "HK", "CA", "KR", "TW", "IT", "ES", "NL", "CH", "SE", "NO", "DK", "FI", "PL"];
const SP = { 750: "AAA", 740: "AA+", 730: "AA", 720: "AA−", 710: "A+", 700: "A", 690: "A−", 680: "BBB+", 670: "BBB", 660: "BBB−", 650: "BB+", 640: "BB", 630: "BB−",
  620: "B+", 610: "B", 600: "B−", 590: "CCC+", 580: "CCC", 570: "CCC−", 560: "CC", 550: "C", 540: "SD", 530: "D" };
const MD = { 750: "Aaa", 740: "Aa1", 730: "Aa2", 720: "Aa3", 710: "A1", 700: "A2", 690: "A3", 680: "Baa1", 670: "Baa2", 660: "Baa3", 650: "Ba1", 640: "Ba2", 630: "Ba3",
  620: "B1", 610: "B2", 600: "B3", 590: "Caa1", 580: "Caa2", 570: "Caa3", 560: "Ca", 550: "C", 540: "C", 530: "D" };
const bk = c => c >= 720 ? "aaa" : c >= 690 ? "a" : c === 660 ? "bbb last" : c >= 660 ? "bbb" : c >= 630 ? "bb" : c >= 600 ? "b" : c >= 550 ? "ccc" : "d";
const rc = (c, lab, tip) => fin(c) ? `<span class="rc ${bk(c)}"${tip ? ` title="${esc(tip)}"` : ""}>${esc(lab || SP[Math.round(c / 10) * 10] || "—")}</span>` : NA;
const AG = [["snp", "S&P"], ["moodys", "Moody's"], ["fitch", "Fitch"]];
const FREQ = { EUR: 1, CHF: 1, SEK: 1, NOK: 1, DKK: 1, PLN: 1 };
const CC = { USD: "US$", SGD: "S$", EUR: "€", GBP: "£", JPY: "¥", AUD: "A$", CAD: "C$", HKD: "HK$" };
const cc = c => CC[c] || c;
const GOVN = { USD: "Treasuries", EUR: "Bunds", GBP: "gilts" };
/* rating steps: code range, colour, dash on the curve chart, key of the matching long-history index */
const BANDS = [["AA", "AAA to AA−", 720, 760, "var(--green)", ""], ["A", "A", 690, 720, "var(--blue)", "6 3"], ["BBB", "BBB", 660, 690, "var(--violet)", ""],
  ["BB", "BB", 630, 660, "var(--orange)", ""], ["B", "B", 600, 630, "var(--red)", "6 3"], ["CCC", "CCC and below", 530, 600, "var(--deepred)", ""]];
const YEARS = [[1, 3], [3, 5], [5, 7], [7, 10], [10, 20], [20, 50]];
const yLab = (a, b) => b >= 50 ? `${a}+` : `${a}–${b}`;
const F = { call: 1, frn: 2, conv: 4, perp: 8, sec: 16, dist: 32, down: 64, up: 128, agency: 256, old: 512 };
const ODD = F.frn | F.conv | F.perp | F.dist;
const FX = [["L", "Local", "In the bond's own currency"], ["SGD", "S$", "What a Singapore dollar investor made, currency moves included"], ["SGDh", "S$ hedged", "Singapore dollars with the exchange rate locked: local return, minus local cash, plus S$ cash"],
  ["USD", "US$", "What a US dollar investor made, currency moves included"], ["USDh", "US$ hedged", "US dollars with the exchange rate locked"]];
const TESTS = {
  carry: { n: "Pays over cash", u: "pts", d: 2, tip: "A year of 10-year yield plus roll-down, minus what 1-year cash pays. Passes at 1 point or more.", why: "Are you paid to leave cash?" },
  real: { n: "Pays over inflation", u: "pts", d: 2, tip: "10-year yield minus the latest inflation print. Passes at 1 point or more.", why: "Does money grow after prices rise?" },
  cushion: { n: "Room for error", u: "× a normal year", d: 2, tip: "How far yields can rise before a year's return is wiped out, divided by how much they normally move in a year. Passes at 1 or more.", why: "Can it absorb a normal bad year?" },
};
const VIEWS = [["cmp", "Compare", "Government and company bonds of this country on one table"], ["gov", "Government", "Every maturity: yield, duration, payoff, history"],
  ["corp", "Companies", "What each rating and maturity pays, and every bond"], ["when", "When to enter", "Three entry tests, their record, and what a bond desk checks"], ["buy", "How to buy", "Funds and individual government bonds"]];

/* ---------------------------------------------------------------- state + data */
let H = null, W = null, ROOT = null, BODY = null, C = "", V = "", LAST = "";
const S = { fx: LS.get("inv-fx") || "SGD", n: LS.get("inv-n") || "10", grid: "y", since: "all", kind: "Newest", f: null };
const J = {};
const get = f => (J[f] ??= fetch("data/invest/" + f, { cache: "no-cache" }).then(r => (r.ok ? r.json() : null)).catch(() => null).then(d => { if (!d) delete J[f]; return d; }));
const home = () => S.fx.startsWith("USD") ? "USD" : "SGD";
const homeCash = () => W.markets[home() === "USD" ? "US" : "SG"].cash[1];
const cashOf = ccy => { const m = ccy === "EUR" ? W.markets.DE : Object.values(W.markets).find(x => x.ccy === ccy); return m?.cash?.[1] ?? null; };
/* yield left after locking the exchange rate: swap the bond currency's 1-year rate for your own */
const hedged = (y, ccy) => { const c = cashOf(ccy); return fin(y) && fin(c) ? (ccy === home() ? y : y - c + homeCash()) : null; };
const L = (m, n) => m?.ladder?.[n] || null;
const long = m => ["30", "20", "15", "10"].find(n => L(m, n));
const tenors = m => Object.keys(m.ladder).map(Number).sort((a, b) => a - b).map(String);
const scoreRow = k => W.score.rows[k];
const behind = m => (Date.parse(W.meta.as_of) - Date.parse(m.as_of)) / 864e5 > 5;            // this market's yields stopped updating
const govName = ccy => GOVN[ccy] || "government bonds";

/* ---------------------------------------------------------------- tables on the house kit */
function reg(id, box, cols, rowsFn, o = {}) {
  if (!H) { box.innerHTML = '<div class="empty">Table kit not loaded.</div>'; return null; }
  const T = (H.TBL[id] ??= { cf: {} });
  if (o.scope != null && T.scope !== o.scope) { T.scope = o.scope; T.cf = {}; T.sort = null; T.shown = o.step; }
  T.sort ??= { ...o.sort }; T.cols = cols; T.step = o.step; T.shown ??= o.step;
  T.rerender = () => {
    if (!box.isConnected) return;
    const rows = H.sortRows(H.applyCF(T, rowsFn()), cols, T.sort), some = o.step ? rows.slice(0, T.shown) : rows;
    box.innerHTML = H.cfBar(id) + H.tableHTML(cols, some, { id, sort: T.sort, rowKey: () => "", noBand: true })
      .replace(`data-tbl="${id}"`, `data-tbl="${id}" data-fit="1" style="max-height:${o.maxH || "none"}"`)
      + (some.length < rows.length ? `<button class="more" data-more="${id}">show ${Math.min(o.step, rows.length - some.length)} more <span class="mut">(${nf(some.length)} of ${nf(rows.length)})</span></button>` : "");
    o.after?.(rows);
  };
  T.rerender();
  return T;
}
const plain = (head, rows, cls = "") => `<div class="wrap inv-w ${cls}"><table><thead><tr>${head.map(([h, tip, l]) => `<th class="nosort${l ? " l" : ""}"${tip ? ` title="${esc(tip)}"` : ""}>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;

/* ---------------------------------------------------------------- charts */
const NS = "http://www.w3.org/2000/svg";
function sv(tag, a, p, txt) { const e = document.createElementNS(NS, tag); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; p?.appendChild(e); return e; }
function stage(box, h, label) {
  box.innerHTML = ""; box.classList.add("chartbox");
  const w = Math.max(300, Math.round(box.clientWidth || 560));
  const svg = sv("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart", width: "100%", role: "img", "aria-label": label }, box);
  const tip = document.createElement("div"); tip.className = "ctip"; box.appendChild(tip);
  const show = (e, html) => {
    tip.innerHTML = html; tip.style.display = "block";
    const b = box.getBoundingClientRect(); let x = e.clientX - b.left + 14, y = e.clientY - b.top + 12;
    if (x + tip.offsetWidth > b.width) x = Math.max(0, e.clientX - b.left - tip.offsetWidth - 14);
    tip.style.left = x + "px"; tip.style.top = y + "px";
  };
  svg.addEventListener("mouseleave", () => { tip.style.display = "none"; });
  return { svg, w, h, show, hide: () => { tip.style.display = "none"; } };
}
const trow = (col, k, v) => `<div>${col ? `<i style="background:${col}"></i>` : ""}${k}<span>${v}</span></div>`;
function ticks(lo, hi, n = 5) {
  const raw = (hi - lo || 1) / n, mag = 10 ** Math.floor(Math.log10(raw)), q = raw / mag, st = (q <= 1 ? 1 : q <= 2 ? 2 : q <= 5 ? 5 : 10) * mag, out = [];
  for (let v = Math.ceil(lo / st) * st; v <= hi + st * 1e-6; v += st) out.push(+v.toFixed(8));
  return out;
}
function mark(p, shape, x, y, col) {
  const a = { fill: col, stroke: "var(--panel)", "stroke-width": 1.5 };
  if (shape === "sq") return sv("rect", { x: x - 4.5, y: y - 4.5, width: 9, height: 9, rx: 1.5, ...a }, p);
  if (shape === "di") return sv("path", { d: `M${x} ${y - 6}L${x + 6} ${y}L${x} ${y + 6}L${x - 6} ${y}Z`, ...a }, p);
  return sv("circle", { cx: x, cy: y, r: 5, ...a }, p);
}
const legend = items => `<div class="legend inv-lg">${items.map(s => `<span><i class="${s.shape || ""}" style="background:${s.color}"></i>${esc(s.name)}</span>`).join("")}</div>`;
/* one row per market, two or three marks on a shared yield axis; click a row to open the market */
function dumbbell(box, rows, series, o) {
  const RH = 18, T = 20, Lx = 118, R = 58, { svg, w, h, show } = stage(box, T + rows.length * RH + 6, o.label);
  const all = rows.flatMap(r => series.map(s => r[s.k])).filter(fin).concat(o.ref ? [o.ref.v] : []), lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * .04;
  const x = v => Lx + (v - lo + pad) / (hi - lo + 2 * pad) * (w - Lx - R);
  for (const t of ticks(lo - pad, hi + pad, 6)) { sv("line", { x1: x(t), x2: x(t), y1: T - 4, y2: h - 4, class: "c-grid" }, svg); sv("text", { x: x(t), y: 11, class: "c-ax", "text-anchor": "middle" }, svg, nf(t, 1) + "%"); }
  if (o.ref) sv("line", { x1: x(o.ref.v), x2: x(o.ref.v), y1: T - 4, y2: h - 4, stroke: "var(--orange)", "stroke-width": 1.5, "stroke-dasharray": "4 3" }, svg);
  rows.forEach((r, i) => {
    const y = T + i * RH + RH / 2, g = sv("g", { class: "inv-row", "data-go": link(r.c, o.view) }, svg), v = series.map(s => r[s.k]).filter(fin);
    sv("rect", { x: 0, y: y - RH / 2, width: w, height: RH, class: "inv-hit" }, g);
    sv("text", { x: Lx - 10, y: y + 3.5, class: "inv-lab", "text-anchor": "end" }, g, r.lab);
    sv("line", { x1: x(Math.min(...v)), x2: x(Math.max(...v)), y1: y, y2: y, stroke: "var(--line2)", "stroke-width": 2 }, g);
    for (const s of series) if (fin(r[s.k])) mark(g, s.shape, x(r[s.k]), y, s.color);
    sv("text", { x: w - 2, y: y + 3.5, class: "inv-end", "text-anchor": "end" }, g, r.end);
    g.addEventListener("mousemove", e => show(e, `<b>${esc(r.tip || r.lab)}</b>` + series.filter(s => fin(r[s.k])).map(s => trow(s.color, s.name, pc(r[s.k]))).join("") + (r.more || "")));
  });
}
/* yield against maturity: the government line and one line per rating */
function curves(box, lines, xs) {
  const h = 268, T = 12, B = 24, Lx = 40, R = 74, { svg, w, show, hide } = stage(box, h, "Yield by years to maturity, government and each rating");
  const ys = lines.flatMap(l => l.pts.map(p => p[1])), lo = Math.min(...ys), hi = Math.max(...ys), pad = (hi - lo) * .06 || .2, q = v => Math.sqrt(v);
  const a = q(Math.min(...xs)), b = q(Math.max(...xs)), x = v => Lx + (q(v) - a) / (b - a) * (w - Lx - R), y = v => T + (hi + pad - v) / (hi - lo + 2 * pad) * (h - T - B);
  for (const t of ticks(lo - pad, hi + pad, 5)) { sv("line", { x1: Lx, x2: w - R, y1: y(t), y2: y(t), class: "c-grid" }, svg); sv("text", { x: Lx - 6, y: y(t) + 3, class: "c-ax", "text-anchor": "end" }, svg, nf(t, hi - lo < .6 ? 2 : 1) + "%"); }
  for (const t of [1, 2, 3, 5, 7, 10, 15, 20, 30].filter(t => t >= Math.min(...xs) && t <= Math.max(...xs))) sv("text", { x: x(t), y: h - 7, class: "c-ax", "text-anchor": "middle" }, svg, t + "y");
  let ends = [];
  for (const l of lines) {
    sv("path", { d: l.pts.map((p, i) => (i ? "L" : "M") + x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1)).join(""), fill: "none", stroke: l.color, "stroke-width": l.gov ? 2.6 : 2, "stroke-dasharray": l.dash || null, "stroke-linejoin": "round" }, svg);
    for (const p of l.pts) sv("circle", { cx: x(p[0]), cy: y(p[1]), r: 3, fill: l.color, stroke: "var(--panel)", "stroke-width": 1 }, svg);
    const e = l.pts[l.pts.length - 1]; ends.push({ x: x(e[0]) + 7, y: y(e[1]) + 3.5, l });
  }
  ends.sort((p, r) => p.y - r.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 12) ends[i].y = ends[i - 1].y + 12;
  const over = ends.length ? ends[ends.length - 1].y - (h - B) : 0; if (over > 0) ends.forEach(e => { e.y -= over; });
  for (const e of ends) { sv("rect", { x: e.x, y: e.y - 7, width: 8, height: 3, rx: 1.5, fill: e.l.color }, svg); sv("text", { x: e.x + 11, y: e.y, class: "inv-end l" }, svg, e.l.name); }
  const hl = sv("line", { y1: T, y2: h - B, class: "c-hl", style: "display:none" }, svg);
  svg.addEventListener("mousemove", e => {
    const r = svg.getBoundingClientRect(), mx = (e.clientX - r.left) * w / r.width, i = xs.reduce((k, v, j) => Math.abs(x(v) - mx) < Math.abs(x(xs[k]) - mx) ? j : k, 0);
    hl.setAttribute("x1", x(xs[i])); hl.setAttribute("x2", x(xs[i])); hl.style.display = "";
    const at = lines.map(l => [l, l.pts.find(p => p[2] === i)]).filter(z => z[1]), g = at.find(z => z[0].gov)?.[1][1];
    if (at.length) show(e, `<b>${nf(xs[i], 0)} years to maturity</b>` + at.slice().sort((p, z) => z[1][1] - p[1][1]).map(([l, p]) => trow(l.color, l.name, pc(p[1]) + (!l.gov && fin(g) ? ` <em>+${nf((p[1] - g) * 100)} bp</em>` : ""))).join("")); else hide();
  });
  svg.addEventListener("mouseleave", () => { hl.style.display = "none"; });
}
/* upright bars around a zero line; the highlighted one is where things stand today */
function columns(items, o = {}) {
  const Hh = o.h || 118, P = 17, v = items.map(i => i.v).filter(fin), hi = Math.max(0, ...v), lo = Math.min(0, ...v), k = (Hh - 2 * P) / (hi - lo || 1), z = P + hi * k;
  return `<div class="inv-cols">${items.map(i => { const top = i.v >= 0 ? z - i.v * k : z, ht = Math.max(2, Math.abs(i.v || 0) * k);
    return `<div class="inv-col${i.on ? " on" : ""}"${i.tip ? ` title="${esc(i.tip)}"` : ""}><div class="pl" style="height:${Hh}px"><u style="top:${z.toFixed(1)}px"></u><i style="top:${top.toFixed(1)}px;height:${ht.toFixed(1)}px"></i>`
      + `<b style="top:${(i.v >= 0 ? top - 16 : top + ht + 1).toFixed(1)}px">${fin(i.v) ? sg(i.v, 1) : "—"}</b></div><span>${i.lab}</span><small>${i.sub || ""}</small>${i.on ? '<em class="inv-now">today</em>' : ""}</div>`; }).join("")}</div>`;
}

/* ---------------------------------------------------------------- shell */
function nav() {
  const only = Object.entries(W.corp).filter(([c]) => !W.markets[c]).sort((a, b) => a[1].name.localeCompare(b[1].name));
  return `<div class="ctl inv-nav">${chip(!C, `data-go="${link()}"`, "World", "All markets side by side")}<span class="sep"></span>`
    + ORDER.filter(c => W.markets[c]).map(c => chip(C === c, `data-go="${link(c, V && V !== "cmp" ? V : "")}"`, c, W.markets[c].name)).join("")
    + `<select data-sel="c" title="Markets where the feed has company bonds but no government curve"><option value="">Companies only…</option>${only.map(([c, m]) => `<option value="${c}"${C === c ? " selected" : ""}>${esc(m.name)}</option>`).join("")}</select></div>`;
}
function draw() {
  const q = hp(), c = (q.get("c") || "").toUpperCase(), y = window.scrollY;
  C = W.markets[c] || W.corp[c] ? c : "";
  const vs = !C ? [] : W.markets[C] ? VIEWS.filter(v => W.corp[C] || v[0] !== "corp") : VIEWS.filter(v => v[0] === "corp");
  V = !C ? "" : vs.some(v => v[0] === q.get("v")) ? q.get("v") : vs[0][0];
  const key = C + V, moved = key !== LAST; LAST = key;
  ROOT.innerHTML = nav() + (vs.length > 1 ? `<div class="ctl isec inv-views"><b class="inv-title">${esc(W.markets[C].name)}</b>${vs.map(v => chip(V === v[0], `data-go="${link(C, v[0])}"`, v[1], v[2])).join("")}</div>` : "") + '<div class="inv-body"></div><p class="inv-cap">Evidence, not investment advice. Prices are not live: check a current quote before you buy.</p>';
  BODY = ROOT.querySelector(".inv-body");
  try { (C ? { cmp: compare, gov: government, corp: companies, when, buy }[V] : world)(); }
  catch (e) { console.error("Invest · " + C + " " + V, e); BODY.innerHTML = '<div class="empty pad">This view could not be drawn. The others still work.</div>'; }
  window.scrollTo(0, moved ? 0 : y);
}
const $ = s => BODY?.querySelector(s);
const fxChips = () => FX.map(([k, l, t]) => chip(S.fx === k, `data-set="fx:${k}"`, l, t)).join("");
const say = (big, small, head = "") => `<div class="inv-say">${head}<p class="big">${big}</p>${small ? `<p class="small">${small}</p>` : ""}</div>`;
const tile = (k, v, d, tip, cls = "") => `<div class="inv-tile ${cls}"${tip ? ` title="${esc(tip)}"` : ""}><span>${k}</span><b>${v}</b><small>${d || ""}</small></div>`;
const dots = e => { if (e.score == null) return NA; const t = Object.entries(TESTS).map(([k, x]) => `${x.n} ${nf(e[k], x.d)} ${e[k] >= 1 ? "passes" : "fails"}`).join(" · "); return `<span class="inv-dots" title="${esc(t + ". Each needs 1 or more.")}">${[0, 1, 2].map(i => `<i class="${i < e.score ? "on" : ""}"></i>`).join("")}</span>`; };
const agencies = m => AG.map(([k, n]) => { const r = m.rating?.[k]; if (!r) return ""; const o = r.o || "";
  return `<span class="inv-ag" title="${esc(`${n} ${r.r}, ${o.toLowerCase() || "no"} outlook${r.d ? ", last action " + day(r.d) : ""}`)}"><small>${n}</small> ${rc(codeOf(r.r), r.r)}${/pos/i.test(o) ? '<b class="pos">▲</b>' : /neg/i.test(o) ? '<b class="neg">▼</b>' : ""}</span>`; }).join("");
const codeOf = s => { const t = String(s).replace("-", "−"); for (const M of [SP, MD]) for (const k in M) if (M[k] === t) return +k; return null; };

/* ================================================================ WORLD */
function world() {
  const M = ORDER.filter(c => W.markets[c]).map(c => ({ c, m: W.markets[c], co: W.corp[c] })), n = S.n, best = Math.max(...M.map(r => r.m.entry.score ?? 0));
  const top = M.filter(r => r.m.entry.score === best).sort((a, b) => b.m.entry.carry - a.m.entry.carry), sr = scoreRow(best), s0 = scoreRow(0), hc = cc(home()), hm = home() === "USD" ? "US" : "SG";
  const gap = f => { const v = M.map(f); return Math.max(...v) - Math.min(...v); }, thin = p => p < 33 ? "thin" : p < 67 ? "about average" : "generous";
  const own = L(W.markets[hm], "10").y, ice = W.credit?.table, sp = Object.values(W.corp).filter(k => k.ig.n >= 10).map(k => k.ig.spr), usc = W.corp.US;
  BODY.innerHTML = say(`<b>${cap(list(top.map(r => the(r.m.name))))}</b> pass ${best} of the 3 entry tests today${best < 3 ? "; no market passes all three" : ""}.`,
    `Since ${W.score.from.slice(0, 4)}, 10-year bonds bought at ${best} of 3 beat cash over the next year ${nf(sr.win)}% of the time (average ${sg(sr.avg)} points). At 0 of 3: ${nf(s0.win)}% (${sg(s0.avg)}).`)
    + `<div class="grid g2"><div class="card">${h3("Government: 10-year yield, before and after locking the exchange rate", "", "Hedged yield = local yield − local 1-year rate + your 1-year rate")}
        <p class="inv-cap">Lock the exchange rate and the gap between the best and worst payer shrinks from ${pts(gap(r => L(r.m, "10").y))} to ${nf(gap(r => hedged(L(r.m, "10").y, r.m.ccy)), 1)}. Most of a high yield abroad pays for currency risk.</p><div id="inv-d1"></div></div>
      <div class="card">${h3("Companies: what they pay over their government", "3–7 years to maturity", "Median yield of plain bonds with 3 to 7 years left, in the currency most of that country's bonds use, against the government yield at the same maturity on the same day")}
        <p class="inv-cap">${ice ? `Extra pay is ${thin(ice.IG.pct)} today. US investment grade: ${nf(ice.IG.oas * 100)} bp, lower on ${nf(ice.IG.pct)}% of days since ${ice.IG.from.slice(0, 4)}. US high yield: ${nf(ice.HY.oas * 100)} bp, lower on ${nf(ice.HY.pct)}%.`
           : `Investment-grade companies pay ${nf(Math.min(...sp))} to ${nf(Math.max(...sp))} bp more than their government, depending on the country. In the US it is ${nf(usc.ig.spr)} bp, and ${nf(usc.hy.spr)} bp for high yield.`}</p><div id="inv-d2"></div></div></div>
    <div class="card"><div class="ctl"><b class="inv-title s">Every market</b>${["2", "5", "10", "30"].map(k => chip(n === k, `data-set="n:${k}"`, k + "-year", `Range, cushion, fall and returns for the ${k}-year bond`)).join("")}<span class="sep"></span><span>Returns in</span>${fxChips()}<span class="count">yields of ${day(W.meta.as_of)}</span></div><div id="inv-t"></div></div>`;
  const gov = { k: "y", name: "10-year yield", color: "var(--blue)", shape: "" }, hed = { k: "h", name: `Hedged to ${hc}`, color: "var(--orange)", shape: "di" };
  dumbbell($("#inv-d1"), M.map(r => { const y = L(r.m, "10").y, h = hedged(y, r.m.ccy); return { c: r.c, lab: r.m.name, y, h, end: pc(h), more: trow("", "1-year rate there", pc(r.m.cash[1])) }; }).sort((a, b) => b.h - a.h),
    [gov, hed], { ref: { v: own }, label: "10-year government yield by market, before and after currency hedging" });
  $("#inv-d1").insertAdjacentHTML("beforeend", legend([gov, hed, { name: `${W.markets[hm].name}'s own 10-year, ${pc(own)}`, color: "var(--orange)", shape: "ln" }]));
  const S2 = [{ k: "g", name: "Government", color: "var(--blue)", shape: "" }, { k: "i", name: "Investment grade", color: "var(--violet)", shape: "sq" }, { k: "h", name: "High yield", color: "var(--orange)", shape: "di" }];
  dumbbell($("#inv-d2"), Object.entries(W.corp).filter(([, k]) => k.ig.n >= 10).map(([c, k]) => ({ c, lab: k.name, g: k.ig.y - k.ig.spr / 100, i: k.ig.y, h: k.hy.n >= 5 ? k.hy.y : null, sp: k.ig.spr, end: `+${k.ig.spr} bp`,
    tip: `${k.name}, ${cc(k.main)} bonds`, more: trow("", "Bonds counted", nf(k.ig.n)) + (k.price_date < W.meta.corp_as_of ? trow("", "Prices from", day(k.price_date)) : "") })).sort((a, b) => b.sp - a.sp), S2, { view: "corp", label: "Company bond yields over government by country" });
  $("#inv-d2").insertAdjacentHTML("beforeend", legend(S2));
  const maxY = Math.max(...M.map(r => L(r.m, "10").y)), cu = Math.max(...M.map(r => L(r.m, n)?.cush || 0)), ret = (r, i) => L(r.m, n)?.hist[S.fx]?.[i] ?? null, fxl = FX.find(x => x[0] === S.fx)[1];
  reg("inv-world", $("#inv-t"), [
    { k: "name", h: "Market", l: true, s: r => r.m.name, f: r => `<span class="inv-cn" data-go="${link(r.c)}"><span class="mk">${r.c}</span> ${esc(r.m.name)}</span>${behind(r.m) ? ` <span class="inv-tags"><i title="This market's yields stopped updating">to ${day(r.m.as_of)}</i></span>` : ""}`, tip: "Click a row to open the market" },
    { k: "score", h: "Tests", gate: "val", gateLabel: "Enter?", s: r => r.m.entry.score, f: r => dots(r.m.entry), tip: "How many of three tests pass: pays 1+ point over cash, 1+ point over inflation, and can absorb a normal year's rise in yields. See When to enter for the record." },
    { k: "y2", h: "2Y", gate: "rate", gateLabel: "Pays %", s: r => L(r.m, "2")?.y ?? null, f: r => fin(L(r.m, "2")?.y) ? nf(L(r.m, "2").y, 2) : NA, tip: "2-year government yield, %" },
    { k: "y10", h: "10Y", s: r => L(r.m, "10").y, f: r => bar(L(r.m, "10").y, maxY, nf(L(r.m, "10").y, 2)), tip: "10-year government yield, %" },
    { k: "y30", h: "Longest", s: r => L(r.m, long(r.m)).y, f: r => `${nf(L(r.m, long(r.m)).y, 2)} <small class="dim">${long(r.m)}Y</small>`, tip: "Yield on the longest maturity in the feed (30, 20 or 15 years), %" },
    { k: "hed", h: `10Y in ${hc}`, s: r => hedged(L(r.m, "10").y, r.m.ccy), f: r => pc(hedged(L(r.m, "10").y, r.m.ccy)).replace("%", ""), tip: `10-year yield after locking the exchange rate into ${hc}, %` },
    { k: "real", h: "Real", s: r => r.m.entry.real, f: r => pnl(r.m.entry.real, 1), tip: "10-year yield minus the latest inflation print, points" },
    { k: "pct", h: "Range", s: r => L(r.m, n)?.pct10 ?? null, f: r => range(L(r.m, n)?.pct10), tip: `Where the ${n}-year yield sits in its own last 10 years: 100 = the highest. A high reading alone did not predict better returns (see When to enter).` },
    { k: "rt", h: "Rating", gate: "risk", gateLabel: `Risk, ${n}Y bond`, s: r => r.m.code, f: r => rc(r.m.code, null, "Average of S&P, Moody's and Fitch"), tip: "Average of the S&P, Moody's and Fitch sovereign ratings" },
    { k: "debt", h: "Debt", s: r => r.m.fiscal.debt_gdp ?? null, f: r => fin(r.m.fiscal.debt_gdp) ? `${nf(r.m.fiscal.debt_gdp)}%` : NA, tip: "Gross government debt as % of GDP (IMF). Singapore's is gross: it borrows to invest, and its assets are larger." },
    { k: "cush", h: "Cushion", s: r => L(r.m, n)?.cush ?? null, f: r => bar(L(r.m, n)?.cush, cu, nf(L(r.m, n)?.cush ?? 0)), tip: `How many basis points the ${n}-year yield can rise over a year before the return hits zero (100 bp = 1 point)` },
    { k: "dd", h: "Worst fall", s: r => L(r.m, n)?.all?.dd.dd ?? null, f: r => { const a = L(r.m, n)?.all; return a ? `<span class="neg" title="${esc(`${mon(a.dd.from)} to ${mon(a.dd.to)}; unbroken record from ${mon(a.from)}`)}">${nf(a.dd.dd)}</span>` : NA; }, tip: `Biggest peak-to-trough loss on a rolling ${n}-year bond, local currency, over each market's unbroken record (hover for dates)` },
    ...["1Y", "3Y", "5Y", "10Y"].map((h, i) => ({ k: "r" + i, h, ...(i ? {} : { gate: "eq", gateLabel: `${n}Y paid, % a year, ${fxl}` }), s: r => ret(r, i), f: r => pnl(ret(r, i)), tip: `Total return on a rolling ${n}-year bond over the last ${h.replace("Y", i ? " years" : " year")}, % a year (${fxl})` })),
    { k: "igy", h: "IG yield", gate: "spr", gateLabel: "Companies, 3–7 years", s: r => r.co?.ig.y ?? null, f: r => fin(r.co?.ig.y) ? `${nf(r.co.ig.y, 2)} <small class="dim">${cc(r.co.main)}</small>` : NA, tip: "Median yield of investment-grade company bonds, in the currency most of them use" },
    { k: "igs", h: "IG extra", s: r => r.co?.ig.spr ?? null, f: r => fin(r.co?.ig.spr) ? nf(r.co.ig.spr) : NA, tip: "Extra yield over the government bond of the same maturity, basis points" },
    { k: "hys", h: "HY extra", s: r => r.co?.hy.spr ?? null, f: r => fin(r.co?.hy.spr) ? nf(r.co.hy.spr) : NA, tip: "The same for high-yield (junk) bonds, basis points; blank with fewer than 5 bonds" },
  ], () => M, { sort: { k: "score", dir: -1, k2: "hed", dir2: -1 } });
}

/* ================================================================ COUNTRY head */
function head(m) {
  const e = m.entry, t = L(m, "10"), fx = hedged(t.y, m.ccy), hc = cc(home()), fs = m.fiscal;
  const flag = k => e[k] >= 1 ? '<i class="ok">✓</i>' : '<i class="no">✕</i>';
  return `<div class="inv-tiles">${tile("Credit rating", rc(m.code), agencies(m), "", "rt")}`
    + tile(`10-year yield${behind(m) ? `, ${day(m.as_of)}` : ""}`, pc(t.y), `${sg(t.chg["1M"], 0)} bp in a month · ${sg(t.chg["1Y"], 0)} in a year`, `Yield of ${day(m.as_of)}. Highest and lowest of the last 10 years: ${pc(t.hi10)} and ${pc(t.lo10)}`)
    + tile(`Over cash ${flag("carry")}`, sg(e.carry, 2), `1-year pays ${pc(m.cash[1])}`, TESTS.carry.tip)
    + tile(`Over inflation ${flag("real")}`, sg(e.real, 2), m.cpi ? `prices ${sg(m.cpi[0], 1)}% to ${mon(m.cpi[1])}` : "", TESTS.real.tip)
    + tile(`Room for error ${flag("cushion")}`, `${nf(t.cush)} bp`, `${nf(e.cushion, 2)}× a normal year's move`, TESTS.cushion.tip)
    + (m.ccy === home() ? "" : tile(`Locked into ${hc}`, pc(fx), `${home() === "USD" ? "US" : "Singapore"} 10-year pays ${pc(L(W.markets[home() === "USD" ? "US" : "SG"], "10").y)}`, "Yield after hedging the exchange rate: local yield − local 1-year rate + your 1-year rate"))
    + tile("Government debt", fin(fs.debt_gdp) ? `${nf(fs.debt_gdp)}%` : "—", fin(fs.interest_rev_pct) ? `of GDP · interest takes ${nf(fs.interest_rev_pct)}% of revenue` : C === "SG" ? "of GDP, gross · mostly invested, not spent" : "of GDP",
      `Gross debt, IMF, ${fs.year}${fin(fs.balance_gdp) ? `; budget balance ${sg(fs.balance_gdp)}% of GDP` : ""}${C === "SG" ? ". Singapore borrows to invest, not to spend: its assets are larger than this debt." : ""}`) + "</div>";
}

/* rating × maturity medians, worked out in pipeline/invest/corp.py: key = rating + bucket, "m" = 3-7 years, "G" = every rating */
const cells = c => Object.fromEntries(Object.entries(W.corp[c]?.cells || {}).map(([k, [n, y, spr, mac, yrs, gov]]) => [k, { n, y, spr, mac, yrs, gov }]));
/* run fn(file) now if the file is here, else once it lands and the reader is still on this page */
const FILES = {};
const corpList = c => (c === "US" ? get("corp_US.json") : get("corp_rest.json").then(d => d?.[c] || null));   // every other country shares one file
function withFile(name, fn, load = () => get(name)) {
  if (FILES[name]) return fn(FILES[name]);
  const key = C + V;
  load().then(D => {
    if (D) { if (D.cols) D.ix = Object.fromEntries(D.cols.map((k, i) => [k, i])); FILES[name] = D; }
    if (ROOT?.isConnected && C + V === key) fn(D);
  }).catch(e => console.error("Invest · " + name, e));
}

/* ================================================================ COMPARE */
function compare() {
  const m = W.markets[C], co = W.corp[C], ice = W.credit?.table;
  BODY.innerHTML = `<div id="inv-say"></div>${head(m)}${ice ? '<div class="grid g2"><div class="card" id="inv-cv"></div><div class="card" id="inv-kept"></div></div>' : '<div class="card" id="inv-cv"></div>'}<div class="card" id="inv-all"></div>${glossary(m)}`;
  const K = cells(C), main = co?.main, same = main === m.ccy || (main === "EUR" && m.ccy === "EUR"), T = ice || {}, us = main === "USD", got = BANDS.filter(b => K[b[0] + "m"]?.n >= 5);
  const igm = co?.ig, bb = K.BBm?.n >= 5 ? K.BBm : null;
  const steps = igm?.y ? `Investment-grade companies pay <b>${nf(igm.spr)} bp</b> more than ${same ? "the government" : `${cc(main)} government bonds`} at 3–7 years${bb ? `, BB-rated <b>${nf(bb.spr)} bp</b> more` : ""}` : "";
  $("#inv-say").innerHTML = say(steps ? `${steps}.` : `The 10-year pays <b>${pc(L(m, "10").y)}</b>. ${co ? `Only ${co.n} company bonds from ${esc(m.name)} are in the feed, too few to compare by rating` : `No company bonds from ${esc(m.name)} are in the feed`}.`,
    us && ice ? `Since ${T.IG.from.slice(0, 4)}, holders of US$ bonds kept ${nf(T.IG.kept, 1)} of the ${pts(T.IG.avg_oas)} a year promised on investment grade, and ${nf(T.BB.kept, 1)} of ${nf(T.BB.avg_oas, 1)} on BB. Defaults, rating cuts and price falls took the rest.`
      : co && same && steps ? `That extra yield is a promise: defaults, rating cuts and price falls take part of it. <a href="${link(C, "buy")}">What bond funds returned →</a>`
      : co && !same ? `These companies borrow mostly in ${cc(main)}, so their bonds are measured against ${cc(main)} government yields, not the local ones above.` : "");
  /* curve chart */
  const use = YEARS.map((_, b) => b).filter(b => K["G" + b]?.n >= 5), cv = $("#inv-cv"), X = use.map(b => K["G" + b].yrs);
  const line = (k, min) => use.map((b, i) => K[k + b]?.n >= min ? [X[i], k === "G" ? K["G" + b].gov : K[k + b].y, i] : null).filter(Boolean);
  const lines = [{ name: "Government", color: "var(--text)", gov: true, pts: line("G", 5) }, ...BANDS.slice(0, 5).map(b => ({ name: b[1], color: b[4], dash: b[5], pts: line(b[0], 5) })).filter(l => l.pts.length > 1)];
  if (lines.length > 1) {
    cv.innerHTML = `${h3("Government against companies, by maturity", `yield %, ${cc(main)}`, "Median yield of plain bonds by rating and years left. The government line is each bond's own same-day, same-maturity government yield.")}<div id="inv-c1"></div>`;
    curves($("#inv-c1"), lines, X);
    if (co.old > co.n / 2) cv.insertAdjacentHTML("beforeend", `<p class="inv-cap">Most prices here date from ${day(co.price_date)}; each is compared with that day's government yield.</p>`);
  } else {
    cv.innerHTML = `${h3("Government yield by maturity", `%, ${cc(m.ccy)}`)}<div id="inv-c1"></div>`;
    const t = tenors(m).map(Number); curves($("#inv-c1"), [{ name: "Government", color: "var(--text)", gov: true, pts: t.map((n, i) => [n, L(m, String(n)).y, i]) }], t);
  }
  if (ice) kept($("#inv-kept"), main);
  /* the one table */
  const f = FREQ[main] || 2, h = home(), wide = a => `<td style="${heat(a, 14)}">${sg(a, 1)}</td>`;
  const dur = got.map(b => T[b[0]]?.dur).filter(fin), rows = [], maxY = Math.max(...tenors(m).map(n => L(m, n).y), ...got.map(b => K[b[0] + "m"].y));
  const showH = m.ccy !== h || (got.length && main !== h);
  const ts = [String(m.cash[0]), "2", "5", "10", long(m)].filter((v, i, a) => L(m, v) && a.indexOf(v) === i);
  const cellH = (y, ccy) => showH ? `<td>${fin(hedged(y, ccy)) ? nf(hedged(y, ccy), 2) : NA}</td>` : "";
  const row = (name, tip, r) => rows.push(`<tr class="${r.cls || ""}"><td class="l" title="${esc(tip)}">${name}</td><td>${bar(r.y, maxY, nf(r.y, 2), r.col)}</td><td>${fin(r.spr) ? "+" + nf(r.spr) : NA}</td>${cellH(r.y, r.ccy)}<td>${rc(r.rt, r.rl)}</td><td>${nf(r.mac, 1)}</td>${r.pay.map(wide).join("")}<td>${pnl(r.w12)}</td><td>${pnl(r.dd)}</td><td>${pnl(r.r10)}</td></tr>`);
  for (const n of ts) { const t = L(m, n); row(`Government, ${n}-year`, `Rolling ${n}-year government bond, ${cc(m.ccy)}; ${t.all ? `unbroken record from ${mon(t.all.from)}` : "record too short to measure"}`, { y: t.y, ccy: m.ccy, rt: m.code, mac: t.mac, pay: [t.pay[1], t.pay[3], t.pay[5]], w12: t.all?.worst12, dd: t.all?.dd.dd, r10: t.hist.L[3], col: "var(--blue)" }); }
  got.forEach((b, i) => { const k = K[b[0] + "m"], t = us ? T[b[0]] : null, n = Math.max(1.5, k.yrs);
    row(`Companies, ${b[1]}`, `Median of ${k.n} ${cc(main)} bonds with 3–7 years left${t ? `; history = US$ ${b[0]} index since ${t.from.slice(0, 4)}` : ""}`, { cls: i ? "" : "inv-cut", y: k.y, spr: k.spr, ccy: main, rt: (b[2] + b[3] - 10) / 2, rl: b[0] === "AA" ? "AA" : b[0], mac: k.mac, pay: [-1, 0, 1].map(s => horizon(k.y, n, k.y + s, k.y, f)), w12: t?.worst12, dd: t?.dd.dd, r10: t?.win["120"], col: b[4] }); });
  $("#inv-all").innerHTML = h3("Every choice in this market", "next 12 months is arithmetic, not a forecast") + plain([["Bond", "", 1], ["Pays %", "Yield today: what you earn a year if you hold to maturity and are paid in full"], ["Over govt", "Extra yield over the government bond of the same maturity, basis points (100 = 1 point)"],
    ...(showH ? [[`In ${cc(h)} %`, `Yield after locking the exchange rate into ${cc(h)}`]] : []), ["Rating", ""], ["Macaulay", "Macaulay duration, years: the average wait for your money, weighted by size. Longer = price moves more."],
    ["Yields −1 pt", "Your 12-month return if yields fall 1 point"], ["No change", "Your 12-month return if yields stay where they are"], ["Yields +1 pt", "Your 12-month return if yields rise 1 point"],
    ["Worst 12m", "Worst 12-month total return in the record, %"], ["Worst fall", "Biggest peak-to-trough loss in the record, %"], ["Last 10y", "Total return over the last 10 years, % a year"]], rows)
    + (!got.length ? "" : `<p class="inv-cap">Company rows are ${cc(main)} bonds with 3–7 years left. ${us && ice ? `Their last three columns are the whole US$ index for that rating since ${T.IG.from.slice(0, 4)}, which holds longer bonds too (duration ${nf(Math.min(...dur))} to ${nf(Math.max(...dur))} years).` : ice ? "Long payoff history by rating exists only for US$ bonds, so their last three columns are blank." : "There is no long payoff history by rating here, so their last three columns are blank."}${co.old > co.n / 2 ? ` Most prices date from ${day(co.price_date)}.` : ""}</p>`);
}
/* what each rating promised and what holders kept */
function kept(box, main) {
  const T = W.credit.table, ks = ["AAA", "AA", "A", "BBB", "BB", "B", "EHY", "EM"], mx = Math.max(...ks.map(k => Math.max(T[k].avg_oas, T[k].oas))) * 1.05, share = k => T[k].kept / T[k].avg_oas * 100, top = ["AAA", "AA", "A", "BBB", "BB", "B", "CCC"].reduce((a, b) => share(b) > share(a) ? b : a), nm = { EHY: "Euro HY", EM: "Emerging" }, w = v => clamp(v / mx * 100, 0, 100).toFixed(1);
  box.innerHTML = h3("What each rating promised, and what holders kept", "points a year over government bonds", "Promised = average extra yield at the start of each month. Kept = the index's return minus government bonds of the same duration. ICE BofA indices, US$ unless named.")
    + `<div class="inv-kept"><div class="hd"><span></span><div class="legend inv-lg"><span><i style="background:color-mix(in srgb,var(--violet) 28%,transparent)"></i>Promised</span><span><i style="background:var(--violet)"></i>Kept</span><span><i class="ln" style="background:var(--orange)"></i>Extra yield today</span></div><em>kept</em><em>now</em><em>worst fall</em></div>${ks.map(k => { const t = T[k], hit = (main === "EUR" && k === "EHY");
      return `<div class="${hit ? "hit" : ""}" title="${esc(`${t.label}, since ${t.from.slice(0, 4)}: promised ${nf(t.avg_oas, 2)}, kept ${nf(t.kept, 2)} points a year. Extra yield now ${nf(t.oas, 2)}, higher than on ${nf(t.pct)}% of days. Worst fall ${nf(t.dd.dd)}% (${mon(t.dd.from)} to ${mon(t.dd.to)}).`)}"><span>${nm[k] || k}</span><div class="t"><i style="width:${w(t.avg_oas)}%"></i><b style="width:${w(t.kept)}%"></b><u style="left:${w(t.oas)}%"></u></div><em>${nf(t.kept, 1)} <small>of ${nf(t.avg_oas, 1)}</small></em><em class="n">${nf(t.oas, 1)}</em><em class="neg">${nf(t.dd.dd)}</em></div>`; }).join("")}</div>`
    + `<p class="inv-cap">${top} kept ${nf(share(top))}% of its promise, the best share of any US$ rating. CCC, off this scale, promised ${nf(T.CCC.avg_oas, 1)} and kept ${nf(T.CCC.kept, 1)}; it fell ${nf(-T.CCC.dd.dd)}% at worst.</p>`;
}
/* ten terms, each worked on this country's 10-year */
function glossary(m) {
  const t = L(m, "10"), up = -t.mod + t.cvx * .005, dn = t.mod + t.cvx * .005, h = home(), hy = hedged(t.y, m.ccy), it = (k, v, s) => `<div><small>${k}</small><b>${v}</b><span>${s}</span></div>`;
  return tap(`What these numbers mean, worked on this market's 10-year`, `<div class="inv-gl">${[
    it("Yield", pc(t.y), "What you earn a year if you buy today, hold to the end and are paid in full."),
    it("Macaulay duration", `${nf(t.mac, 1)} years`, "The average wait for your money. Shorter than 10 because coupons arrive along the way."),
    it("Modified duration", nf(t.mod, 1), `Price falls about ${nf(t.mod, 1)}% if yields rise 1 point.`),
    it("Convexity", nf(t.cvx), `The bend in that line: really ${nf(up, 1)}% if yields rise 1 point, ${sg(dn, 1)}% if they fall 1.`),
    it("DV01", nf(t.dv01, 3), `A move of 1 basis point (0.01) is worth ${nf(t.dv01 * 100, 2)} on a 10,000 holding.`),
    it("Carry and roll", pc(t.carry), `A year's income plus ${sg(t.roll, 0)} bp of slide as the 10-year becomes a 9-year, if yields stand still.`),
    it("Cushion", `${nf(t.cush)} bp`, `Yields can rise this much in a year before you lose money. They normally move ${nf(t.vol)} bp.`),
    it("Real yield", sg(m.entry.real, 2), `${pc(t.y)} minus ${m.cpi ? pc(m.cpi[0], 1) : "—"} inflation.`),
    ...(m.ccy === h || !fin(hy) ? [] : [it(`Locked into ${cc(h)}`, pc(hy), `${pc(t.y)} − ${pc(m.cash[1])} (1-year here) + ${pc(homeCash())} (1-year at home).`)]),
    it("Spread", "bp", "A company bond's yield minus the government's at the same maturity: pay for default, rating cuts and harder selling."),
  ].join("")}</div>`);
}

/* ================================================================ GOVERNMENT */
function government() {
  const m = W.markets[C], T = tenors(m), t = L(m, "10"), rr = T.filter(n => +n >= 2 && fin(L(m, n).per_risk)), bestN = rr.length ? rr.reduce((a, b) => L(m, b).per_risk > L(m, a).per_risk ? b : a) : null, mx = k => Math.max(...T.map(n => Math.abs(L(m, n)[k] || 0)));
  const fxl = FX.find(x => x[0] === S.fx)[1], hist = n => L(m, n).hist[S.fx] || [], q = t.pct10;
  BODY.innerHTML = say(`The 10-year pays <b>${pc(t.y)}</b>${fin(q) ? `, ${q >= 50 ? "higher" : "lower"} than on ${nf(Math.min(99, q >= 50 ? q : 100 - q))}% of days in the last 10 years` : ""}. Yields can rise <b>${pts(t.cush / 100, 2)}</b> over a year before you lose money.`,
      bestN ? (L(m, bestN).per_risk > 0 ? `Best pay for the risk today: the ${bestN}-year, ${sg(L(m, bestN).carry - m.cash[1], 2)} points over cash for a normal yearly price swing of ${nf(L(m, bestN).mod * L(m, bestN).vol / 100, 1)}%.` : "No maturity pays more than 1-year cash if yields stand still.") : "")
    + head(m) + `<div class="card">${h3("Which maturity")}${plain([["Maturity", "", 1], ["Pays %", "Yield today"], ["1M", "Change in the last month, bp"], ["1Y", "Change in the last year, bp"], ["10y range", "Where today's yield sits in its last 10 years; 100 = the highest"],
      ["Macaulay", "Average wait for your money, years"], ["Modified", "% price move for a 1-point move in yield"], ["Convexity", "How much the price line bends in your favour"], ["DV01", "Price move per 100 face for 1 bp"], ["Roll bp", "How much lower the yield is one year shorter on the curve: the slide you earn if nothing changes"],
      ["12m if flat", "12-month return if the curve does not move, %"], ["Cushion bp", "Rise in yield that wipes out the 12-month return"], ["Normal year", "How much this yield usually moves in a year, bp (last 12 months of daily moves)"], ["Pay for risk", "12-month return over cash, divided by a normal yearly price swing. Higher is better."]],
      T.map(n => { const e = L(m, n); return `<tr class="${n === bestN ? "self" : ""}"><td class="l"><b>${n}-year</b></td><td>${bar(e.y, mx("y"), nf(e.y, 2), "var(--blue)")}</td><td>${sg(e.chg["1M"], 0)}</td><td>${sg(e.chg["1Y"], 0)}</td><td>${range(e.pct10)}</td><td>${nf(e.mac, 1)}</td><td>${nf(e.mod, 1)}</td><td>${nf(e.cvx, e.cvx < 10 ? 1 : 0)}</td><td>${nf(e.dv01, 3)}</td><td>${fin(e.roll) ? sg(e.roll, 0) : NA}</td><td>${nf(e.carry, 2)}</td><td>${bar(e.cush, mx("cush"), fin(e.cush) ? nf(e.cush) : "", "var(--green)")}</td><td>${nf(e.vol)}</td><td>${fin(e.per_risk) ? pnl(e.per_risk, 2) : NA}</td></tr>`; }))}</div>
    <div class="grid g2"><div class="card">${h3("If yields move, your next 12 months", "total return %", "Income plus price change if the whole curve shifts by this much over the year. Arithmetic, not a forecast.")}${plain([["", "", 1], ...W.meta.shocks.map(s => [s ? `${sg(s / 100, s % 100 ? 1 : 0)} pt` : "Same", ""])], T.map(n => `<tr><td class="l">${n}-year</td>${L(m, n).pay.map(v => `<td style="${heat(v, 22)}">${sg(v, 1)}</td>`).join("")}</tr>`), "heat")}</div>
      <div class="card">${h3("Growth of 100 over ten years", `income reinvested, ${cc(m.ccy)}`)}<div id="inv-g"></div></div></div>
    <div class="grid g2"><div class="card"><div class="ctl"><b class="inv-title s">What it paid</b><span>% a year in</span>${fxChips()}</div>${plain([["", "", 1], ["1Y", ""], ["3Y", ""], ["5Y", ""], ["10Y", ""], ["Worst 12m", "Worst 12-month return in the record, local currency"], ["Worst fall", "Biggest peak-to-trough loss, local currency"], ["Up years", "Share of 12-month periods with a gain, local currency"], ["Record from", "Start of the unbroken record behind the last columns"]],
        T.map(n => { const a = L(m, n).all; return `<tr title="${esc(a ? `Unbroken record from ${mon(a.from)}. Biggest fall ran ${mon(a.dd.from)} to ${mon(a.dd.to)}.` : "Record too short to measure")}"><td class="l">${n}-year</td>${[0, 1, 2, 3].map(i => `<td>${pnl(hist(n)[i])}</td>`).join("")}<td>${pnl(a?.worst12)}</td><td>${pnl(a?.dd.dd)}</td><td>${pc(a?.win12, 0)}</td><td class="dim">${a ? a.from.slice(0, 4) : NA}</td></tr>`; }))}<p class="inv-cap">Returns in ${fxl}; worst, fall and up years are local currency.</p></div>
      <div class="card">${h3("Year by year", `total return %, ${cc(m.ccy)}`)}<div id="inv-y"></div><p class="inv-cap">* to ${mon(W.meta.hist_to)}</p></div></div>${glossary(m)}`;
  const g = m.growth, col = { 2: "var(--blue)", 5: "var(--green)", 10: "var(--orange)", 30: "var(--violet)", 20: "var(--violet)" }, [gy, gm] = g.start.split("-").map(Number);
  lineChart($("#inv-g"), { height: 232, series: ["2", "5", "10", "30", "20"].filter(n => g[n] && (n !== "20" || !g["30"])).map(n => ({ name: `${n}-year`, color: col[n], width: 2, fmt: v => nf(v, 0), pts: g[n].map((v, i) => { const k = gy * 12 + gm + i; return [new Date(Date.UTC(Math.floor(k / 12), k % 12, 0)).toISOString().slice(0, 10), v]; }) })) });
  const ys = Object.keys(t.cal), yt = ["2", "5", "10", long(m)].filter((n, i, a) => L(m, n) && a.indexOf(n) === i), now = W.meta.hist_to;
  $("#inv-y").innerHTML = plain([["", "", 1], ...ys.map(y => [y === now.slice(0, 4) ? `${y}*` : `’${y.slice(2)}`, y === now.slice(0, 4) ? `to ${mon(now)}` : ""])], yt.map(n => `<tr><td class="l">${n}-year</td>${ys.map(y => { const v = L(m, n).cal[y]; return fin(v) ? `<td style="${heat(v, 18)}">${sg(v, 0)}</td>` : `<td>${NA}</td>`; }).join("")}</tr>`), "heat");
}

/* ================================================================ COMPANIES */
const PRESET = {
  all: ["All bonds", "Everything in the feed for this country, largest first.", {}, { k: "out", dir: -1 }],
  steady: ["Steady income", "Rated A− or better, 1 to 5 years left, issues of US$300m or more, highest yield first.", { lo: 690, y0: 1, y1: 5, plain: 1 }, { k: "y", dir: -1 }],
  paid: ["Best paid for its rating", "Investment grade, US$300m or more, ranked by extra yield over bonds of the same rating, length and currency. The market may know something the agencies do not: compare Priced as with the rating.", { lo: 660, y0: 1, y1: 50, plain: 1, rv: 1 }, { k: "rv", dir: -1 }],
  bb: ["BB, 2 to 7 years", "The step just below investment grade, 2 to 7 years left, issues of US$300m or more, highest yield first.", { lo: 630, hi: 660, y0: 2, y1: 7, plain: 1 }, { k: "y", dir: -1 }],
  disc: ["Priced below 90", "Investment grade under 90, issues of US$300m or more: more of the return arrives at maturity, less in coupons.", { lo: 660, px: 90, plain: 1 }, { k: "px", dir: 1 }],
};
/* verdict and grid come from world.json, so they show at once; the bond list (up to 2 MB) follows */
function companies() {
  const co = W.corp[C], main = co.main, old = co.old / co.n, ix = W.credit?.table.IG;
  if (!S.f || S.f.c !== C) S.f = { c: C, p: "all", b: "", yb: "", ccy: "", q: "", fresh: false, one: false };
  const f = S.f, lc = W.markets[C]?.ccy;
  BODY.innerHTML = say(co.ig.y ? `Investment-grade companies from ${the(esc(co.name))} pay <b>${pc(co.ig.y)}</b> for 3–7 years, <b>${nf(co.ig.spr)} bp</b> over ${cc(main)} government bonds${co.hy.y ? `; high yield pays <b>${pc(co.hy.y)}</b>` : ""}.`
      : `${co.n < 30 ? "Only " : ""}${nf(co.n)} bonds from ${the(esc(co.name))} are in the feed${co.hy.y ? `; its high-yield bonds pay <b>${pc(co.hy.y)}</b> for 3–7 years` : ""}.`,
      `${co.ig.y ? `${nf(co.n)} bonds from ${nf(co.issuers)} issuers` : `${nf(co.issuers)} issuers`}, mostly in ${cc(main)}. ${old > .5 ? `<b class="warn">${nf(old * 100)}% of prices are from ${day(co.price_date)}</b>, so check a live quote; spreads use that day's government yields.` : main === "USD" && ix ? `US$ investment-grade extra yield has been lower than today on ${nf(ix.pct)}% of days since ${ix.from.slice(0, 4)}.` : ""}${lc && !co.ccy.some(x => x[0] === lc) ? ` ${cc(lc)} company bonds are not in the feed${C === "SG" ? "; the S$ company funds are under How to buy" : ""}.` : ""}`)
    + `<div class="card"><div class="ctl"><b class="inv-title s">What each rating and maturity pays</b>${[["y", "Yield %"], ["spr", "Over government, bp"], ["mac", "Macaulay, years"], ["n", "Bonds"]].map(([k, l]) => chip(S.grid === k, `data-set="grid:${k}"`, l)).join("")}<span class="count">${cc(main)} · median of plain bonds · tap a cell to list them</span></div><div id="inv-grid"></div></div>
    <div class="card" id="inv-find"><div class="ctl inv-pre">${Object.entries(PRESET).map(([k, p]) => chip(f.p === k, `data-pre="${k}"`, p[0], p[1])).join("")}<span class="sep"></span>${chip(f.one, "data-one", "One per company", "Keeps each company's top bond on this list; open a row to reach the rest")}<input type="search" id="inv-q" placeholder="Company…" value="${esc(f.q)}" autocomplete="off"></div>
      <div class="ctl"><span>Rating</span>${chip(!f.b, 'data-band=""', "Any")}${BANDS.map(b => chip(f.b === b[0], `data-band="${b[0]}"`, b[1])).join("")}<span class="sep"></span><span>Years</span>${chip(f.yb === "", 'data-yb=""', "Any")}${YEARS.map(([a, b], j) => chip(f.yb === j, `data-yb="${j}"`, yLab(a, b))).join("")}
      ${co.ccy.length > 1 ? `<span class="sep"></span>${chip(!f.ccy, 'data-ccy=""', "All currencies")}${co.ccy.map(([k]) => chip(f.ccy === k, `data-ccy="${k}"`, cc(k))).join("")}` : ""}${old < .5 && co.old ? `<span class="sep"></span>${chip(f.fresh, "data-fresh", "Fresh prices only", `Hides ${nf(co.old)} bonds whose last price is not from the latest session`)}` : ""}<span class="count" id="inv-n"></span></div><p class="inv-cap">${PRESET[f.p][1]}${f.p === "paid" && old <= .5 ? " Old prices are left out." : ""}</p><div id="inv-ct"><div class="loading">Loading ${nf(co.n)} bonds…</div></div></div>`;
  gridPaint(cells(C));
  S.D = null;
  withFile("corp_" + C, D => { if (D) bondList(D, f, old); else $("#inv-ct").innerHTML = '<div class="empty pad">The bond list for this country is not built.</div>'; }, () => corpList(C));
}
function bondList(D, f, old) {
  const i = D.ix, g = (r, k) => r[i[k]], sp = r => D.issuers[g(r, "iss")] || g(r, "fam");
  const only = rows => { if (!f.one) return rows; const { k, dir } = PRESET[f.p][3], j = i[k], seen = new Set(); return rows.slice().sort((a, b) => (a[j] == null) - (b[j] == null) || dir * (a[j] - b[j])).filter(r => !seen.has(g(r, "fam")) && seen.add(g(r, "fam"))); };
  const rowsFn = () => { const p = PRESET[f.p][2], b = f.b && BANDS.find(x => x[0] === f.b), y = f.yb === "" ? null : YEARS[f.yb], q = f.q.trim().toLowerCase();
    return only(D.rows.filter(r => { const rt = g(r, "rt"), yr = g(r, "yrs"), fl = g(r, "fl");
      return (!p.lo || rt >= p.lo) && (!p.hi || rt < p.hi) && (!p.y0 || yr >= p.y0 && yr < p.y1) && (!p.plain || !(fl & (ODD | F.agency)) && g(r, "out") >= 3e8) && (!p.px || g(r, "px") < p.px) && (!p.rv || g(r, "rv") > 0 && (old > .5 || !(fl & F.old)))
        && (!b || rt >= b[2] && rt < b[3]) && (!y || yr >= y[0] && yr < y[1]) && (!f.ccy || g(r, "ccy") === f.ccy) && (!f.fresh || !(fl & F.old)) && (!q || sp(r).toLowerCase().includes(q) || g(r, "fam").toLowerCase().includes(q)); })); };
  const tags = r => { const x = g(r, "fl"), t = []; for (const [k, l, tip, cls] of [["call", "callable", "The company can repay early, which caps your gain if yields fall", ""], ["frn", "floating", "Coupon resets with short rates", ""], ["conv", "convertible", "Can turn into shares, so its yield looks low", ""], ["perp", "perpetual", "No maturity date", ""], ["sec", "secured", "Backed by specific assets", ""], ["dist", "distressed", "Priced for a real chance of not being repaid", "red"], ["down", "cut", "Rating cut in the last 12 months", "red"], ["up", "raised", "Rating raised in the last 12 months", "grn"], ["old", "old price", "Last price is not from the latest session", ""]]) if (x & F[k]) t.push(`<i class="${cls}" title="${esc(k === "old" ? `${tip}: ${day(g(r, "pd"))}` : tip)}">${l}</i>`); return t.length ? `<span class="inv-tags">${t.join("")}</span>` : ""; };
  const n1 = (k, d) => ({ k, s: r => g(r, k), f: r => fin(g(r, k)) ? nf(g(r, k), d) : NA });
  reg("inv-corp", $("#inv-ct"), [
    { k: "name", h: "Bond", l: true, s: sp, f: r => `<span class="inv-bond" data-bond="${D.rows.indexOf(r)}"><span class="nm" title="${esc(g(r, "desc"))}">${esc(sp(r))}</span>${tags(r)}</span>`, tip: "Click a row for its payoff" },
    { k: "rt", h: "S&P · Moody's", gate: "risk", gateLabel: "Safety", s: r => g(r, "rt"), f: r => fin(g(r, "snp")) || fin(g(r, "mdy")) ? `<span class="inv-2r">${rc(g(r, "snp"), SP[g(r, "snp")])}${rc(g(r, "mdy"), MD[g(r, "mdy")])}</span>` : fin(g(r, "fit")) ? rc(g(r, "fit"), SP[g(r, "fit")] + " F", "Rated by Fitch only") : NA, tip: "Ratings on this bond. Sorts and filters by the lowest of S&P, Moody's and Fitch (750 = AAA, 660 = BBB−, the last investment grade)." },
    { k: "imp", h: "Priced as", s: r => g(r, "imp"), f: r => rc(g(r, "imp")), tip: "The rating whose bonds trade at this company's average spread, all its unsecured bonds together. Lower than the official rating = the market is more worried than the agencies." },
    { k: "ccy", h: "Ccy", gate: "term", gateLabel: "Terms", s: r => g(r, "ccy"), f: r => cc(g(r, "ccy")), tip: "Currency of the bond" }, { ...n1("cpn", 2), h: "Coupon", tip: "Interest paid a year, % of face value" }, { ...n1("yrs", 1), h: "Matures", f: r => g(r, "mat") ? `${mon(g(r, "mat"))} <small class="dim">${nf(g(r, "yrs"), 1)}y</small>` : NA, tip: "When it is repaid; sorts and filters by years left" },
    { ...n1("px", 1), h: "Price", gate: "rate", gateLabel: "Pays", tip: "Price per 100 of face value; you get 100 back at maturity" }, { ...n1("y", 2), h: "Yield %", f: r => bar(g(r, "y"), 12, fin(g(r, "y")) ? nf(g(r, "y"), 2) : ""), tip: "What you earn a year at this price if held to the end and paid in full (lowest of the call and maturity dates)" },
    { ...n1("spr", 0), h: "Extra", tip: "Extra yield over the same-currency government bond of the same maturity, on the bond's own price date, bp" }, { k: "rv", h: "vs peers", s: r => g(r, "rv"), f: r => fin(g(r, "rv")) ? sg(g(r, "rv"), 0) : NA, tip: "Extra yield compared with the median of bonds with the same currency, rating and maturity range, bp. Plus = pays more than its peers." },
    { ...n1("mac", 1), h: "Macaulay", gate: "qual", gateLabel: "Price risk", tip: "Macaulay duration: average wait for your money, years" }, { ...n1("mod", 1), h: "Mod.", tip: "Modified duration: % price move for a 1-point move in yield" }, { ...n1("cvx", 0), h: "Cvx", tip: "Convexity: how much the price line bends in your favour" },
    { k: "be", h: "Room", s: r => g(r, "spr") > 0 && g(r, "mod") > .5 ? g(r, "spr") / g(r, "mod") : null, f: r => g(r, "spr") > 0 && g(r, "mod") > .5 ? nf(g(r, "spr") / g(r, "mod")) : NA, tip: "How far its extra yield can widen in a year before it does worse than the government bond: extra yield ÷ modified duration, bp" },
    { k: "out", h: "Size", s: r => g(r, "out"), f: r => fin(g(r, "out")) ? (g(r, "out") >= 1e9 ? nf(g(r, "out") / 1e9, 1) + "bn" : nf(g(r, "out") / 1e6) + "m") : NA, tip: "Face value outstanding, US$. Bigger issues are easier to sell." },
  ], rowsFn, { scope: C + f.p, sort: PRESET[f.p][3], step: 60, maxH: "72vh", after: rows => { const e = $("#inv-n"); if (e) e.textContent = `${nf(rows.length)} ${f.one ? "companies" : "bonds"} · median ${pc(med(rows.map(r => g(r, "y"))))}`; } });
  S.D = D;
}
function gridPaint(K) {
  const k = S.grid, d = { y: 2, spr: 0, mac: 1, n: 0 }[k], bs = BANDS.filter(b => YEARS.some((_, j) => K[b[0] + j]?.n >= 3)), v = bs.flatMap(b => YEARS.map((_, j) => K[b[0] + j]?.n >= 3 ? K[b[0] + j][k] : null)).filter(fin), hi = Math.max(...v), lo = Math.min(...v), sc = x => k === "n" ? Math.sqrt(x / hi) : (x - lo) / (hi - lo || 1);
  const gov = k === "y" ? `<tr class="inv-gov"><td class="l">Government</td>${YEARS.map((_, j) => `<td>${K["G" + j]?.n >= 3 ? nf(K["G" + j].gov, 2) : NA}</td>`).join("")}</tr>` : "";
  $("#inv-grid").innerHTML = !v.length ? '<div class="empty">Too few rated bonds to group by rating.</div>' : plain([["", "", 1], ...YEARS.map(([a, b]) => [`${yLab(a, b)} years`, ""])], [gov, ...bs.map(b => `<tr><td class="l">${rc((b[2] + b[3] - 10) / 2, b[0])} ${b[1]}</td>${YEARS.map((_, j) => { const x = K[b[0] + j]; return x?.n >= 3 ? `<td class="cell${S.f.b === b[0] && S.f.yb === j ? " sel" : ""}" data-cell="${b[0]}:${j}" style="${tint(sc(x[k]))}" title="${esc(`${x.n} bonds: yield ${pc(x.y)}, ${nf(x.spr)} bp over government, Macaulay ${nf(x.mac, 1)} years`)}">${nf(x[k], d)}</td>` : `<td>${NA}</td>`; }).join("")}</tr>`)], "heat");
}
/* one bond's payoff, under its row */
function bondDetail(tr, r) {
  const next = tr.nextElementSibling;
  if (next?.classList.contains("inv-x")) { next.remove(); return; }
  tr.parentElement.querySelectorAll(".inv-x").forEach(x => x.remove());
  const D = S.D, g = k => r[D.ix[k]], f = FREQ[g("ccy")] || 2, n = g("yrs"), y = g("y"), c = g("cpn") ?? 0, odd = g("fl") & (F.frn | F.conv | F.perp), ok = fin(n) && fin(y) && n > .1 && !odd, sh = W.meta.shocks, cu = ok ? cushion(c, n, y, f) : null, sp = D.issuers[g("iss")];
  const pays = ok ? sh.map(s => horizon(c, n, Math.max(-5, y + s / 100), y, f)) : null;
  const rate = AG.map(([, l], j) => [l, [g("snp"), g("mdy"), g("fit")][j], j === 1 ? MD : SP]).filter(x => x[1]).map(x => `<span class="inv-ag"><small>${x[0]}</small> ${rc(x[1], x[2][x[1]])}</span>`).join("") || '<span class="na">not rated</span>';
  const row = document.createElement("tr"); row.className = "inv-x";
  row.innerHTML = `<td colspan="${tr.children.length}"><div class="inv-xb"><div class="h"><b>${esc(g("desc"))}</b> ${rate} <a href="#issuer=${encodeURIComponent(g("fam"))}">${esc(sp)}: all bonds and rating history →</a></div>`
    + (pays ? `<div class="p"><small>Your next 12 months if its yield moves</small><div class="inv-pay">${pays.map((v, j) => `<div style="${heat(v, 18)}"><small>${sh[j] ? sg(sh[j] / 100, sh[j] % 100 ? 1 : 0) + " pt" : "same"}</small><b>${sg(v, 1)}%</b></div>`).join("")}</div></div>` : `<div class="p"><small>${g("fl") & F.perp ? "No maturity date" : g("fl") & F.frn ? "Its coupon resets with short rates" : g("fl") & F.conv ? "It can turn into shares" : "Matures within weeks"}, so a 12-month payoff table would mislead.</small></div>`)
    + `<div class="q">${[["Held to the end", `${pc(y)} a year`, "if the company pays in full"], ["Yield can rise", fin(cu) ? `${nf(cu)} bp` : "—", "in a year before you lose money"], ["Price move per point", fin(g("mod")) ? `${nf(g("mod"), 1)}%` : "—", "modified duration"], ["Similar bonds pay", fin(g("rv")) ? `${pc(y - g("rv") / 100)}` : "—", fin(g("rv")) ? `this one ${g("rv") >= 0 ? "pays" : "gives up"} ${nf(Math.abs(g("rv")))} bp ${g("rv") >= 0 ? "more" : ""}` : "too few to compare"], ["Price from", day(g("pd")), g("fl") & F.old ? "not the latest session" : "latest session"]].map(x => `<div><small>${x[0]}</small><b>${x[1]}</b><small>${x[2]}</small></div>`).join("")}</div>`
    + (g("fl") & F.call ? '<p class="inv-cap">Callable: if yields fall the company can repay early, so the gains on the left are the most you would see, not a promise. Call dates are not in the feed.</p>' : "") + "</div></td>";
  tr.after(row);
}

/* ================================================================ WHEN */
function when() {
  const m = W.markets[C], e = m.entry, k = e.score, sr = k != null ? scoreRow(k) : null, G = W.signals, since = S.since, val = r => since === "all" ? r.avg : r.post, cnt = r => since === "all" ? r.n : r.n_post;
  const miss = Object.keys(TESTS).filter(t => !(e[t] >= 1)).map(t => `${TESTS[t].n.toLowerCase()} (${nf(e[t], 2)})`), late = W.score.rows.every(r => r.late < 0);
  const bl = (b, u) => b.lo <= -9 ? `below ${nf(b.hi, b.hi % 1 ? 1 : 0)}` : b.hi >= 9 ? `${nf(b.lo, b.lo % 1 ? 1 : 0)} or more` : `${b.lo}–${b.hi}`;
  BODY.innerHTML = say(sr ? `${cap(the(esc(m.name)))} passes <b>${k} of 3</b> entry tests.${miss.length ? ` Short of the 1.00 needed: ${list(miss)}.` : ""}` : `${esc(m.name)}: one of the three tests has no current reading.`,
      sr ? `Across 22 markets since ${W.score.from.slice(0, 4)}, 10-year bonds bought at ${k} of 3 beat cash over the next year <b>${nf(sr.win)}%</b> of the time (average ${sg(sr.avg)} points). The worst year trailed cash by ${nf(Math.abs(sr.worst))} points.` : "")
    + `<div class="inv-gates">${Object.entries(TESTS).map(([t, x]) => { const v = e[t], ok = v >= 1, B = G[t].buckets, now = B?.find(b => v >= b.lo && v < b.hi), mx = 3;
      return `<div class="card ${ok ? "ok" : "no"}" title="${esc(x.tip)}"><div class="h"><i class="${ok ? "ok" : "no"}">${ok ? "✓" : "✕"}</i><b>${x.n}</b><span>${x.why}</span></div><div class="g"><u style="width:${clamp((v + 1) / (mx + 1) * 100, 0, 100).toFixed(0)}%"></u><s style="left:${(2 / (mx + 1) * 100).toFixed(0)}%"></s></div><div class="v"><b>${nf(v, 2)}</b> <small>${x.u} · needs 1.00</small></div>
        ${columns(B.map(b => ({ v: val(b), lab: bl(b), sub: `${nf(b.win)}% won`, on: b === now, tip: `${cnt(b)} monthly entries. Average next-12-month return over cash ${sg(val(b), 1)} points; worst ${nf(b.worst)}; since 2010 ${sg(b.post, 1)}.` })), { h: 104 })}</div>`; }).join("")}</div>
    <div class="grid g2"><div class="card"><div class="ctl"><b class="inv-title s">All three together</b>${chip(since === "all", 'data-set="since:all"', `Since ${W.score.from.slice(0, 4)}`)}${chip(since === "post", 'data-set="since:post"', "Since 2010")}</div>
        ${columns(W.score.rows.map(r => ({ v: val(r), lab: `${r.lo} of 3`, sub: since === "all" ? `${nf(r.win)}% won` : `${nf(r.n_post)} entries`, on: r.lo === k, tip: `${cnt(r)} monthly entries in 22 markets. Worst 12 months ${nf(r.worst)}.` })), { h: 150 })}
        <p class="inv-cap">Bars: average return over cash in the next 12 months, points. Higher scores did better in ${W.score.right[0]} of ${W.score.right[1]} markets${late ? ", yet bonds bought in 2021–22, before the big rise in yields, lost to cash on average at every score" : ""}.</p></div>
      <div class="card">${h3("Tests that did not hold up", "tried the same way, no reliable record", "Same data, same rule: right sign before and after 2010 and a t-value of 2 or more. These failed.")}${[["Yield high against its own 10 years", G.value.t, `today: ${fin(e.value) ? ord(e.value) + " percentile" : "—"}`], ["Yields already falling (trend)", G.trend.t, `today: ${fin(e.trend) ? sg(e.trend, 2) : "—"}`], ...(W.credit ? [["Credit spreads narrowing", W.credit.signals.IG_trend.t, "company bonds"], ["Banks easing loan terms", W.credit.signals.IG_banks.t, "company bonds"]] : [])].map(([n, t, s]) => `<div class="inv-fail"><i class="no">✕</i><b>${n}</b><span>${s}</span><em>t ${nf(t, 1)}</em></div>`).join("")}
        <p class="inv-cap">For comparison, the three tests above score t ${nf(G.carry.t, 1)}, ${nf(G.real.t, 1)} and ${nf(G.cushion.t, 1)}. A ${fin(e.value) && e.value > 80 ? "high yield like today's" : "yield that is high for its history"} is not a signal by itself.</p></div></div>
    ${!W.credit ? "" : `<div class="grid g2">${["IG", "HY"].map(x => { const B = W.credit.buckets[x], t = W.credit.table[x], nr = B.rows.find(r => r.here);
      return `<div class="card">${h3(x === "IG" ? "Company bonds, investment grade" : "Company bonds, high yield", `extra yield now ${nf(t.oas, 2)}, ${ord(t.pct)} percentile`, "US$ index: the longest record there is, and it sets the tone for other markets. Bars: next-12-month return over government bonds of the same duration, by the extra yield at the start.")}
        ${columns(B.rows.map(r => ({ v: r.avg, lab: r.hi >= 99 ? `${r.lo}+` : r.lo ? `${r.lo}–${r.hi}` : `under ${r.hi}`, sub: `${nf(r.win)}% won`, on: r.here, tip: `${r.n} months in ${r.spells} separate spells since ${B.from.slice(0, 4)}. Worst ${nf(r.worst)}.` })), { h: 130 })}
        <p class="inv-cap">${nr ? `Starting from today's level, the next year averaged ${sg(nr.avg)} points against government bonds and won ${nf(nr.win)}% of the time.` : ""}</p><div class="inv-sp" data-path="${x}"></div></div>`; }).join("")}</div>`}
    <div class="card">${h3("What a bond desk checks each morning", "US market, today against its own history")}<div id="inv-w"></div><p class="inv-cap"><a href="#tab=decide">Where futures put the Fed's rate over the next year →</a></p></div>`;
  if (W.path) { for (const el of BODY.querySelectorAll("[data-path]")) { const p = W.path[el.dataset.path], [y0, m0] = p.start.split("-").map(Number); lineChart(el, { height: 120, legend: false, series: [{ name: "Extra yield", color: "var(--accent)", width: 1.8, fmt: v => nf(v, 1), pts: p.v.map((v, i) => { const t = y0 * 12 + m0 - 1 + i * p.step; return [new Date(Date.UTC(Math.floor(t / 12), t % 12 + 1, 0)).toISOString().slice(0, 10), v]; }) }] }); } }
  const N = { slope: ["10-year minus 2-year yield", "Below zero has come before most US recessions; the climb back above zero often comes with rate cuts."], move: ["Expected swing in yields (MOVE)", "What options say yields will do in a year, bp. High = nervous; cushions need to be bigger."], tp: ["Term premium, 10-year", "Extra pay for locking money up rather than rolling short bills. Higher = long bonds pay better for their risk."],
    real: ["Inflation-protected 10-year yield", "What the government pays after inflation. High = more left after inflation if held to the end."], be: ["Inflation priced in, 10 years", "The inflation rate at which normal and inflation-linked Treasuries pay the same."], ig: ["Investment-grade extra yield", "Low = little pay for default and downgrade risk."], hy: ["High-yield extra yield", "The credit market's fear gauge."],
    bbgap: ["BB minus BBB", "Pay for stepping from investment grade into junk. Narrow = buyers are reaching for yield."], cccgap: ["CCC minus B", "Widening while the rest is calm = stress starting at the weakest companies."], banks: ["Banks tightening loan terms, net", "Above zero = more banks making borrowing harder. Quarterly."], drift: ["Rating cuts per raise, 90 days", "S&P and Fitch actions on the bonds here. Above 1 = more cuts than raises."] }, keys = Object.keys(N);
  $("#inv-w").innerHTML = plain([["", "", 1], ["Now", ""], ["3 months ago", ""], ["Against its history", "0 = lowest on record, 100 = highest"], ["As of", ""]], W.watch.slice().sort((a, b) => keys.indexOf(a.k) - keys.indexOf(b.k)).map(w => { const u = w.u === "%" ? "%" : w.u.startsWith("bp") ? " bp" : w.u.startsWith("%") ? "%" : "", d = w.k === "drift" ? 2 : w.u === "%" ? 2 : w.k === "banks" ? 1 : 0; return `<tr title="${esc(N[w.k][1])}"><td class="l">${N[w.k][0]}</td><td><b>${fin(w.v) ? nf(w.v, d) + u : "—"}</b></td><td>${fin(w.ago) ? nf(w.ago, d) + u : w.k === "drift" ? `<span class="dim">${w.dn} cuts, ${w.up} raises</span>` : NA}</td><td>${fin(w.pct) ? `${range(w.pct)} <small class="dim">since ${w.from}</small>` : NA}</td><td class="dim">${day(w.date)}</td></tr>`; }), "watch");
}

/* ================================================================ BUY */
function buy() {
  const m = W.markets[C], euro = m.ccy === "EUR", asia = ["SG", "HK", "KR", "TW", "IN", "CN"].includes(C), R = W.funds.rows.filter(r => r.c === C || (euro && r.c === "EUR") || (asia && r.c === "EM") || (C !== "US" && r.c === "US"));
  const far = r => C !== "US" && (r.c === "US" || (r.c === "EM" && C === "SG" && !r.sg)), near = R.filter(r => !far(r)), us = R.filter(far), sz = v => !fin(v) ? NA : v >= 1e9 ? nf(v / 1e9, v >= 1e10 ? 0 : 1) + "bn" : nf(v / 1e6) + "m";
  const fund = f => f ? `<b class="tk" title="${esc(f.n)}">${f.t}</b> <small class="dim">${fin(f.er) || fin(f.aum) ? `${fin(f.er) ? nf(f.er, 2) + "%" : "fee n/a"} · ${fin(f.aum) ? cc(f.ccy || "USD") + " " + sz(f.aum) : "size n/a"}` : "fee, size n/a"}</small>` : NA;
  const side = r => `<span class="inv-k ${r.side === "gov" ? "g" : "c"}">${r.side === "gov" ? "government" : "companies"}</span>`;
  const COL = [["what", "Holds", "", 1, r => esc(r.what)], ["side", "Kind", "", 1, side], ["sg", "Singapore-listed", "Traded on SGX: fee a year and size", 1, r => fund(r.sg)], ["eu", "Europe-listed", "UCITS funds on the London exchange: fee a year and size", 1, r => fund(r.eu)], ["us", "US-listed", "US funds: fee a year and size", 1, r => fund(r.us)],
    ["us", "Pays %", "Trailing 12-month payout, US-listed fund", 0, r => fin(r.us?.yld) ? nf(r.us.yld, 1) : NA], ["us", "1Y", "Total return, US-listed fund, US$", 0, r => pnl(r.us?.r1y)], ["us", "5Y a year", "Total return, US-listed fund, US$", 0, r => pnl(r.us?.a5y)]];
  const tbl = rs => { const cs = COL.filter(c => rs.some(r => r[c[0]])); return plain(cs.map(c => [c[1], c[2], c[3]]), rs.map(r => `<tr>${cs.map(c => `<td${c[3] ? ' class="l"' : ""}>${c[4](r)}</td>`).join("")}</tr>`)); };
  BODY.innerHTML = say(near.some(r => r.c !== "EM") ? `A fund buys the whole ${euro && C !== "DE" ? "euro-area " : ""}market in one trade; a single bond fixes your yield and the day you are repaid.` : `No fund for ${the(esc(m.name))} alone is in the data. ${near.length ? "The nearest are the Asia and emerging-market funds" : "The US$ funds"} below${near.length ? "" : " are the nearest liquid choice"}.`,
      "Fees and size only; nothing here is a recommendation. US-listed funds can withhold US tax on payouts to investors abroad, so compare the Europe-listed version.")
    + `<div class="card">${h3("Funds", [["sg", "Singapore", W.funds.sg_as_of], ["eu", "Europe", W.funds.eu_as_of], ["us", "US", W.funds.us_as_of]].filter(x => x[2] && R.some(r => r[x[0]])).map(x => `${x[1]} ${day(x[2])}`).join(" · "))}${near.length ? tbl(near) : ""}${us.length ? (near.length ? tap(`US$ bond funds (${us.length})`, tbl(us)) : tbl(us)) : ""}</div><div class="card" id="inv-iss"></div>`;
  if (C !== "US" && C !== "SG") { $("#inv-iss").innerHTML = `${h3("Single government bonds")}<p class="inv-cap">The feed has no list of individual ${esc(m.name)} government bonds. <a href="${link(C, "gov")}">The maturity table</a> shows what each length pays today.</p>`; return; }
  $("#inv-iss").innerHTML = '<div class="loading">Loading…</div>';
  withFile(`issues_${C}.json`, D => issues(D, m));
}
function issues(D, m) {
  if (!D) { $("#inv-iss").innerHTML = '<div class="empty">List of government bonds not built yet.</div>'; return; }
  /* newest = the latest issue at each original length ("on the run"), usually the most traded */
  const term = r => Math.round((Date.parse(r.mat) - Date.parse(r.iss)) / 31557600000), fresh = new Map();
  for (const r of D.rows) if (r.iss && fin(r.y) && ["Note", "Bond", "Green bond"].includes(r.kind) && r.iss >= `${+D.meta.as_of.slice(0, 4) - 3}`) { const t = r.kind + term(r); if (!fresh.has(t) || fresh.get(t).iss < r.iss) fresh.set(t, r); }
  const NEW = "Newest", kinds = [NEW, ...new Set(D.rows.map(r => r.kind))], k = kinds.includes(S.kind) ? S.kind : NEW, pick = x => x === NEW ? [...fresh.values()] : D.rows.filter(r => r.kind === x), b = D.meta.bills, face = C === "US" ? "Treasury" : "SGS";
  $("#inv-iss").innerHTML = `<div class="ctl"><b class="inv-title s">Single government bonds</b>${kinds.map(x => chip(k === x, `data-set="kind:${x}"`, `${x === NEW ? "Newest of each length" : x === "Inflation-linked" ? x : x + "s"} <span class="dim">${pick(x).length}</span>`, { [NEW]: "The latest issue at each length: usually the easiest to trade", Bill: "Repaid within a year, no coupon", Note: "Issued with 2 to 10 years to run", Bond: C === "US" ? "Issued with 20 or 30 years to run" : "Singapore Government Securities", "Inflation-linked": "Coupon and face value rise with US inflation; quoted on a real yield, so no price estimate here", "Floating rate": "Coupon resets each week with the 13-week bill" }[x])).join("")}
    ${b ? `<span class="count">Treasury bills at auction: 6-month ${pc(b["0.5"]?.y)} (${day(b["0.5"]?.date)}), 1-year ${pc(b["1.0"]?.y)} (${day(b["1.0"]?.date)})</span>` : ""}</div><div id="inv-it"></div><p class="inv-cap">Yield and price are estimates read off today's ${face} curve, not quotes. List as of ${day(D.meta.list_as_of)}.</p>`;
  const n = (key, d, h, tip, x = {}) => ({ k: key, h, tip, s: r => r[key] ?? null, f: r => fin(r[key]) ? nf(r[key], d) : NA, ...x });
  reg("inv-issues", $("#inv-it"), [
    { k: "mat", h: "Matures", l: true, s: r => r.mat, f: r => `<b>${day(r.mat)}</b>`, tip: "Date you get the face value back" }, { k: "id", h: C === "US" ? "CUSIP" : "ISIN", l: true, s: r => r.id, f: r => `<span class="mono" title="${esc(r.code || "")}">${esc(r.id)}</span>`, tip: "The code a broker needs" },
    n("yrs", 1, "Years", "Years to maturity"), n("cpn", 3, "Coupon", "Interest a year, % of face"), n("y", 2, "Yield % ≈", "Estimated from today's curve at this maturity", { gate: "rate", gateLabel: "Estimate" }), n("px", 2, "Price ≈", "Price per 100 that gives that yield, before accrued interest"),
    n("mac", 1, "Macaulay", "Average wait for your money, years", { gate: "qual", gateLabel: "Price risk" }), n("mod", 1, "Modified", "% price move for a 1-point move in yield"), n("cvx", 0, "Convexity", "How much the price line bends in your favour"),
    { k: "out", h: `Size ${cc(m.ccy)}`, gate: "size", gateLabel: "Issue", s: r => r.out, f: r => fin(r.out) ? nf(r.out / 1e3, 1) + "bn" : NA, tip: "Amount outstanding" }, { k: "iss", h: "Issued", s: r => r.iss, f: r => r.iss ? mon(r.iss) : NA, tip: "First issue date" },
  ], () => pick(k), { scope: C + k, sort: { k: "mat", dir: 1 }, step: 40, maxH: "60vh" });
}

/* ---------------------------------------------------------------- events */
function onClick(e) {
  const t = e.target, st = t.closest("[data-set]");
  if (st) { const [k, v] = st.dataset.set.split(":"); S[k] = v; if (k === "fx" || k === "n") LS.set("inv-" + k, v); if (k === "grid") { gridPaint(cells(C)); st.parentElement.querySelectorAll('[data-set^="grid:"]').forEach(b => b.classList.toggle("on", b === st)); } else draw(); return; }
  const f = S.f, hit = s => t.closest(s);
  let b;
  if ((b = hit("[data-pre]"))) Object.assign(f, { p: b.dataset.pre, b: "", yb: "", q: "", one: b.dataset.pre !== "all" });
  else if ((b = hit("[data-one]"))) f.one = !f.one;
  else if ((b = hit("[data-band]"))) f.b = b.dataset.band;
  else if ((b = hit("[data-yb]"))) f.yb = b.dataset.yb === "" ? "" : +b.dataset.yb;
  else if ((b = hit("[data-ccy]"))) f.ccy = b.dataset.ccy;
  else if ((b = hit("[data-fresh]"))) f.fresh = !f.fresh;
  else if ((b = hit("[data-cell]"))) { const [r, y] = b.dataset.cell.split(":"), same = f.b === r && f.yb === +y; Object.assign(f, { p: "all", one: false, q: "", b: same ? "" : r, yb: same ? "" : +y, ccy: same ? "" : W.corp[C].main }); }
  if (b) { const T = H.TBL["inv-corp"]; if (T) T.shown = T.step; draw(); return; }
  if (t.closest("th") || t.closest("a") || t.closest(".inv-x") || t.closest("[data-go]")) return;           // sort, links and navigation belong to app.js
  const tr = t.closest("tbody tr"); if (!tr) return;
  const bd = tr.querySelector("[data-bond]"); if (bd) { bondDetail(tr, S.D.rows[+bd.dataset.bond]); return; }
  const go = tr.querySelector("[data-go]"); if (go) location.hash = go.dataset.go;
}
let qt = 0;
function onInput(e) { if (e.target.id !== "inv-q") return; clearTimeout(qt); const v = e.target.value; qt = setTimeout(() => { S.f.q = v; const T = H.TBL["inv-corp"]; if (S.D && T) { T.shown = T.step; T.rerender(); } }, 160); }
function onChange(e) { const s = e.target.closest("select[data-sel]"); if (s) location.hash = link(s.value, s.value ? "corp" : ""); }

function mount(main, route, helpers) {
  try {
    if (!live()) return false;
    if (helpers) H = helpers;
    main.innerHTML = '<div id="inv-root" class="inv"><div class="loading">Loading…</div></div>';
    const root = ROOT = main.querySelector("#inv-root");
    root.addEventListener("click", onClick); root.addEventListener("input", onInput); root.addEventListener("change", onChange);
    if (W) draw();
    else Promise.all([get("world.json"), LOCAL ? get("_local.json") : null]).then(([d, x]) => { if (root !== ROOT || !root.isConnected) return; if (!d) { root.innerHTML = '<div class="empty pad">Bond data for this tab has not been built yet.</div>'; return; } W = x ? { ...d, ...x, watch: d.watch.concat(x.watch) } : d; draw(); }).catch(e => console.error("Invest · draw", e));
    void route;
    return true;
  } catch (e) { console.error("Invest · mount", e); return false; }
}
window.Invest = { live, mount, PUBLIC_ON, _m: { dirty, horizon, cushion } };
