/* sovereign.js — Bonds & Credit ▸ Sovereign: every government's debt, who holds it and what it costs (lane SOV_C, 2026-10-25).
   ONE global: window.Sovereign = { live(), mount(main, route, helpers) }. Loaded as an ES module BEFORE app.js so the
   TABS list can ask live() while app.js evaluates; app.js's renderSovereign() calls mount() and shows "not available" when
   it returns false. `helpers` is app.js's own table kit (tableHTML, TBL, cfBar, applyCF, sortRows) so every matrix here
   gets the house sort + ▾ column filters + cfBar pills; a bare call without helpers falls back to plain tables.
   Ship switch: PUBLIC_ON (false = localhost only until the owner says "publish sovereign").
   Data: data/sovereign/{debt,curves,holders,bilateral}.json (pipeline/sovereign/*), loaded once on first mount;
   ?fixture=1 (or #…&fx=1) reads data/sovereign_fixture/ instead (pipeline/sovereign/fixture.py — synthetic numbers).
   A missing file degrades only the cards that need it ("not built yet"), never the tab.
   Hash: #tab=sovereign&p=overview|country|owners|yields|interest&c=<ISO3>&h=<holder ISO3>; the last page is remembered in
   localStorage["sov-page"], the scope chip in ["sov-scope"]. Colours: CSS variables only (light / dark / skins follow). */
import { lineChart, PAL } from "./charts.js?v=4";

const PUBLIC_ON = true;   // owner: "publish sovereign" 2026-10-25
const LOCAL = /^(127\.0\.0\.1|localhost|\[::1\]|::1)$/.test(location.hostname);
const live = () => PUBLIC_ON === true || LOCAL;

/* ---------------------------------------------------------------- small helpers */
const fin = v => typeof v === "number" && Number.isFinite(v);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const NA = '<span class="na">—</span>';
const nf = (v, dp = 0) => v.toLocaleString("en-US", { minimumFractionDigits: dp, maximumFractionDigits: dp });
const sg = (v, dp = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + nf(Math.abs(v), dp);
const usd = v => { if (!fin(v)) return "—"; const a = Math.abs(v); return a >= 1000 ? "$" + nf(v / 1000, a >= 10000 ? 1 : 2) + " tn" : a >= 10 ? "$" + nf(v, 0) + " bn" : "$" + nf(v, 1) + " bn"; };
const pc = (v, dp = 1) => fin(v) ? nf(v, dp) + "%" : "—";
const yl = v => fin(v) ? nf(v, 2) + "%" : "—";
const cell = (v, fn) => fin(v) ? fn(v) : NA;
/* stress colouring: on this tab red = adds to strain (more debt, dearer debt, yields up), green = eases it */
const stress = (v, dp = 1, unit = "") => fin(v) ? `<span class="${v > 0 ? "neg" : v < 0 ? "pos" : "zero"}">${sg(v, dp)}${unit}</span>` : NA;
const plain = (v, dp = 1, unit = "") => fin(v) ? `${sg(v, dp)}${unit}` : NA;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const LS = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
const hp = () => new URLSearchParams(location.hash.replace(/^#/, ""));
const fixtureMode = () => new URLSearchParams(location.search).get("fixture") === "1" || hp().get("fx") === "1";
const base = () => (fixtureMode() ? "data/sovereign_fixture/" : "data/sovereign/");
/* "2026Q2" · "2026-Q2" · "2026-06" · "2026-06-30" · "2026" → an ISO date the time axis can read */
function pdate(p) {
  const s = String(p ?? ""); let m;
  if ((m = s.match(/^(\d{4})-?Q([1-4])$/i))) return `${m[1]}-${["03-31", "06-30", "09-30", "12-31"][m[2] - 1]}`;
  if ((m = s.match(/^(\d{4})-(\d{2})$/))) return `${m[1]}-${m[2]}-15`;
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
  if (/^\d{4}$/.test(s)) return `${s}-12-31`;
  return null;
}
/* $ amounts in the US block may arrive in $, $m or $bn: normalise to $bn */
const toBn = v => !fin(v) ? null : Math.abs(v) > 1e9 ? v / 1e9 : Math.abs(v) > 2e5 ? v / 1e3 : v;

/* ---------------------------------------------------------------- reference maps (fallbacks only; data names win) */
const CORE = [["USA", "US", "United States"], ["IND", "IN", "India"], ["JPN", "JP", "Japan"], ["KOR", "KR", "Korea"], ["HKG", "HK", "Hong Kong SAR"],
  ["TWN", "TW", "Taiwan"], ["CAN", "CA", "Canada"], ["SGP", "SG", "Singapore"], ["GBR", "GB", "United Kingdom"], ["DEU", "DE", "Germany"],
  ["FRA", "FR", "France"], ["CHE", "CH", "Switzerland"], ["NLD", "NL", "Netherlands"], ["ITA", "IT", "Italy"], ["ESP", "ES", "Spain"],
  ["SWE", "SE", "Sweden"], ["DNK", "DK", "Denmark"], ["NOR", "NO", "Norway"], ["POL", "PL", "Poland"], ["FIN", "FI", "Finland"],
  ["AUS", "AU", "Australia"], ["CHN", "CN", "China"]];
const CORE3 = new Set(CORE.map(c => c[0]));
const I2_3 = Object.fromEntries(CORE.map(c => [c[1], c[0]]));
const NAMES = Object.fromEntries(CORE.map(c => [c[0], c[2]]));
Object.assign(NAMES, { CYM: "Cayman Islands", LUX: "Luxembourg", BEL: "Belgium", IRL: "Ireland", ISR: "Israel", BRA: "Brazil", MEX: "Mexico",
  SAU: "Saudi Arabia", THA: "Thailand", PHL: "Philippines", ARE: "UAE", KWT: "Kuwait", BMU: "Bermuda", BHS: "Bahamas", VGB: "British Virgin Islands",
  PAK: "Pakistan", AGO: "Angola", LKA: "Sri Lanka", KEN: "Kenya", ZMB: "Zambia", EGY: "Egypt", ARG: "Argentina", IDN: "Indonesia", ZAF: "South Africa",
  TUR: "Türkiye", AUT: "Austria", PRT: "Portugal", GRC: "Greece", NZL: "New Zealand", MYS: "Malaysia", CHL: "Chile", COL: "Colombia", PER: "Peru",
  NGA: "Nigeria", VNM: "Vietnam", BGD: "Bangladesh", ETH: "Ethiopia", GHA: "Ghana", LAO: "Laos", MNG: "Mongolia", OTH: "All other", XXX: "Unallocated" });
const CUSTODIAL = new Set(["CYM", "LUX", "BEL", "IRL", "BMU", "BHS", "VGB"]);
/* holder types, stacking order bottom → top; side D = residents, F = non-residents. The six IMF investor-base types plus the
   US build-up's own split (government accounts, domestic private, foreign private); residual layers cover sides not split. */
const HTYPES = [["cb", "Central bank", "var(--violet)", "D"], ["intragov", "Government trust funds", "color-mix(in srgb,var(--violet) 45%,var(--blue))", "D"],
  ["dom_banks", "Domestic banks", "var(--blue)", "D"], ["dom_nonbanks", "Domestic non-banks", "color-mix(in srgb,var(--blue) 45%,var(--panel))", "D"],
  ["dom_private", "Domestic private", "color-mix(in srgb,var(--blue) 70%,var(--panel))", "D"],
  ["for_official", "Foreign official", "var(--amber)", "F"], ["for_banks", "Foreign banks", "var(--orange)", "F"], ["for_nonbanks", "Foreign non-banks", "var(--red)", "F"],
  ["for_private", "Foreign private", "color-mix(in srgb,var(--red) 65%,var(--orange))", "F"]];
const SIDE = s => HTYPES.filter(t => t[3] === s);
/* holders.json `parts` (the pct keys that sum to 100 for that country) may also name the unsplit sides */
const PART = Object.fromEntries([...HTYPES, ["domestic", "Domestic, not split", "color-mix(in srgb,var(--blue) 30%,var(--panel2))", "D"], ["foreign", "Foreign, not split", "color-mix(in srgb,var(--orange) 55%,var(--panel))", "F"]].map(t => [t[0], t]));
const PORDER = Object.keys(PART);
const BASIS_L = { imf_ie: "IMF interest paid ('ie')", eurostat_d41: "Eurostat interest payable (D.41)", derived_pb_minus_ob: "primary balance − overall balance (IMF)", wb: "World Bank interest payments" };
const basisL = c => { const b = c?.basis?.interest_gdp; return b ? (BASIS_L[b] || b) : "—"; };
const yrTag = (y, la) => fin(y) && fin(la) && y < la ? `<sup class="sov-yr" title="latest value is for ${y}; ${la} not published yet">’${String(y).slice(2)}</sup>` : "";
const SRC_L = { us_tic: "TIC", imf_pip: "IMF PIP", wb_ids: "World Bank IDS" };
const INSTR_L = { treasuries: "Treasuries", debt_securities_all_issuers: "all debt securities", debt_securities_lt: "LT debt securities", loans_bilateral: "official loans" };
const srcL = s => SRC_L[s] || s || "—", instrL = s => INSTR_L[s] || String(s || "—").replace(/_/g, " ");
const REG_COL = ["var(--blue)", "var(--violet)", "var(--orange)", "var(--amber)", "var(--green)", "var(--accent)", "var(--red)"];
const BUCKETS = [["Comfortable", "ok", "var(--green)"], ["Watch", "watch", "var(--amber)"], ["Strained", "str", "var(--red)"]];
const BK = Object.fromEntries(BUCKETS.map(b => [b[0], b]));
const PAGES = [
  ["overview", "Overview", "Every government ranked: debt, what it costs, who holds it and how the curve moved, with a carry-stress verdict."],
  ["country", "Country", "One government in depth: holders over time, debt path with the IMF forecast, interest bill, effective rate vs market yields, r − g."],
  ["owners", "Who owns whom", "Which countries hold a government's debt (US: TIC; others: IMF portfolio positions; EM loans: World Bank IDS) and what a holder owns."],
  ["yields", "Yields vs debt", "Does more debt mean higher yields? The cross-country scatter, the per-country correlation by tenor and every curve with its 1-year moves."],
  ["interest", "Interest burden", "The interest bill: share of revenue, effective rate vs today's 10Y, what the bill would be repriced at the curve, and the 1-year change."],
];
const PIDS = PAGES.map(p => p[0]);

/* ---------------------------------------------------------------- data */
let LOAD = null, LOADBASE = null, D = null, M = null;
function load() {
  const b = base();
  if (LOAD && LOADBASE === b) return LOAD;
  LOADBASE = b; M = null;
  const get = n => fetch(b + n, { cache: "no-cache" }).then(r => (r.ok ? r.json() : null)).catch(() => null);
  LOAD = Promise.all(["debt.json", "curves.json", "holders.json", "bilateral.json"].map(get)).then(([debt, curves, holders, bilateral]) => {
    D = { debt, curves, holders, bilateral };
    try { M = buildModel(D); } catch (e) { console.error("Sovereign · model", e); M = { rows: [], by3: {}, err: String(e) }; }
    return M;
  });
  return LOAD;
}
/* series[metric][year] per the contract; series[year][metric] and [[year, v]…] are read too */
const SER = new WeakMap();
function ser(c, k) {
  if (!c || !c.series) return null;
  let m = SER.get(c); if (!m) SER.set(c, (m = {}));
  if (k in m) return m[k];
  const s = c.series; let out = null;
  if (Array.isArray(s[k])) out = Object.fromEntries(s[k].filter(Array.isArray).map(p => [String(p[0]).slice(0, 4), p[1]]));
  else if (s[k] && typeof s[k] === "object") out = s[k];
  else { const o = {}; for (const y in s) { const r = s[y]; if (/^\d{4}$/.test(y) && r && typeof r === "object" && fin(r[k])) o[y] = r[k]; } out = Object.keys(o).length ? o : null; }
  return (m[k] = out);
}
const at = (c, k, y) => { const v = ser(c, k)?.[String(y)]; return fin(v) ? v : null; };
function latest(c, k, y) { for (let t = y; t >= y - 2; t--) { const v = at(c, k, t); if (v != null) return { v, y: t }; } return { v: null, y: null }; }
const years = (c, k) => Object.keys(ser(c, k) || {}).filter(y => /^\d{4}$/.test(y) && fin(ser(c, k)[y])).map(Number).sort((a, b) => a - b);
const nameOf = i3 => M?.by3?.[i3]?.name || TICNAME[i3] || NAMES[i3] || i3;
let TICNAME = {};

function buildModel(Dd) {
  const debt = Dd.debt?.countries || {}, mk = Dd.curves?.markets || {}, hold = Dd.holders?.countries || {}, wedge = Dd.curves?.wedge || {};
  const asYear = +String(Dd.debt?.meta?.as_of || new Date().toISOString()).slice(0, 4);
  TICNAME = Object.fromEntries((Dd.holders?.us?.tic?.holders || []).map(h => [h.iso3, h.name]));
  for (const [k, list] of [["holder", Dd.bilateral?.holders_of], ["issuer", Dd.bilateral?.holdings_by]]) for (const L_ of Object.values(list || {})) for (const x of L_ || []) if (x?.name && x[k] && !TICNAME[x[k]]) TICNAME[x[k]] = x.name;
  const ids = new Set(Object.keys(debt));
  for (const i2 of Object.keys(mk)) if (I2_3[i2]) ids.add(I2_3[i2]);
  if (!Dd.debt) for (const i3 of Object.keys(hold)) ids.add(i3);          // holders-only codes (aggregates such as EMU) join only when debt.json is missing
  const rows = [];
  for (const i3 of ids) {
    const c = debt[i3] || null, i2 = c?.iso2 || CORE.find(x => x[0] === i3)?.[1] || null, m = i2 ? mk[i2] : null, h = hold[i3] || null;
    const la = fin(c?.last_actual_year) ? c.last_actual_year : (years(c, "debt_gdp").filter(y => y < asYear).pop() ?? null);
    const L = k => (la != null ? latest(c, k, la) : { v: null, y: null });
    const dg = L("debt_gdp"), gd = L("gdp_usd_bn"), du = L("debt_usd_bn"), ig = L("interest_gdp"), ir = L("interest_rev_pct");
    const ef = L("eff_rate"), rg = L("r_minus_g"), fg = L("fiscal_gap"), pb = L("primary_balance_gdp"), ng = L("nominal_growth"), st = L("debt_stab_pb");
    const yo = c?.yoy || {};
    const T = k => (fin(m?.tenors?.[k]?.y) ? m.tenors[k].y : null);
    const y02 = T("02Y"), y05 = T("05Y"), y10 = T("10Y"), y30 = T("30Y");
    const bpd = (a, b) => (fin(a) && fin(b) ? (a - b) * 100 : null);
    const t10 = m?.tenors?.["10Y"] || {};
    const sl = m?.slopes || {};
    const slope = (calc, given) => (fin(calc) ? calc : fin(given) ? (Math.abs(given) < 6 ? given * 100 : given) : null);
    const hp_ = h?.pct || {};
    const foreign = fin(hp_.foreign) ? hp_.foreign : SIDE("F").some(([k]) => fin(hp_[k])) ? SIDE("F").reduce((s, [k]) => s + (hp_[k] || 0), 0) : null;
    const fpriv = fin(hp_.for_nonbanks) ? hp_.for_nonbanks : fin(hp_.for_private) ? hp_.for_private : fin(foreign) && fin(hp_.for_official) ? foreign - hp_.for_official : null;
    const w = i2 ? wedge[i2] : null;
    const debtU = fin(du.v) ? du.v : fin(dg.v) && fin(gd.v) ? dg.v * gd.v / 100 : null;
    const infl = la != null ? latest(c, "inflation", la + 1).v : null;
    const r = {
      iso3: i3, iso2: i2, name: c?.name || NAMES[i3] || m?.name || i3, region: c?.region || "—", core: c ? !!c.core : CORE3.has(i3), ccy: c?.ccy || "",
      la, c, m, h, debt_gdp: dg.v, gdp_usd: gd.v, debt_usd: debtU,
      d_pp: fin(yo.debt_gdp_pp) ? yo.debt_gdp_pp : fin(dg.v) && fin(at(c, "debt_gdp", la - 1)) ? dg.v - at(c, "debt_gdp", la - 1) : null,
      d_pct: fin(yo.debt_lcu_pct) ? yo.debt_lcu_pct : fin(yo.debt_usd_pct) ? yo.debt_usd_pct : null, d_pct_usd: yo.debt_usd_pct ?? null,
      int_gdp: ig.v, int_y: ig.y, int_rev: fin(ir.v) ? ir.v : fin(ig.v) && fin(L("revenue_gdp").v) ? ig.v / L("revenue_gdp").v * 100 : null,
      rev_gdp: L("revenue_gdp").v, rev_y: L("revenue_gdp").y,
      int_pp: fin(yo.interest_gdp_pp) ? yo.interest_gdp_pp : null, int_pct: fin(yo.interest_pct) ? yo.interest_pct : null,
      int_usd: fin(ig.v) && fin(gd.v) ? ig.v * gd.v / 100 : null,
      eff: ef.v, eff_y: ef.y, rmg: rg.v, gap: fg.v, pb: pb.v, g: ng.v, stab: st.v, infl,
      y02, y05, y10, y30, d10_1y: fin(t10.d1y_bp) ? t10.d1y_bp : null, d10_1w: t10.d1w_bp ?? null, d10_1m: t10.d1m_bp ?? null, d10_3m: t10.d3m_bp ?? null,
      d02_1y: m?.tenors?.["02Y"]?.d1y_bp ?? null, d30_1y: m?.tenors?.["30Y"]?.d1y_bp ?? null,
      s2s10: slope(bpd(y10, y02), sl.s2s10), s5s30: slope(bpd(y30, y05), sl.s5s30), s2s10_d1y: fin(sl.s2s10_d1y_bp) ? sl.s2s10_d1y_bp : null,
      real10: fin(m?.real_10y) ? m.real_10y : fin(y10) && fin(infl) ? y10 - infl : null,
      wedge: fin(w?.wedge_bp) ? w.wedge_bp : fin(y10) && fin(ef.v) ? (y10 - ef.v) * 100 : null,
      int_now: fin(w?.interest_now_gdp) ? w.interest_now_gdp : ig.v, int_rep: fin(w?.interest_repriced_gdp) ? w.interest_repriced_gdp : fin(dg.v) && fin(y10) ? dg.v * y10 / 100 : null,
      foreign, cb: fin(hp_.cb) ? hp_.cb : null, fpriv, fpriv_basis: fin(hp_.for_nonbanks) ? "foreign non-banks" : fin(hp_.for_private) ? "foreign private" : fin(fpriv) ? "foreign private (foreign − foreign official)" : null,
    };
    rows.push(r);
  }
  scoreRows(rows);
  const by3 = Object.fromEntries(rows.map(r => [r.iso3, r]));
  const regs = {}; rows.forEach(r => { if (r.region && r.region !== "—") regs[r.region] = (regs[r.region] || 0) + 1; });
  const regions = Object.keys(regs).sort((a, b) => regs[b] - regs[a] || a.localeCompare(b));
  const regCol = Object.fromEntries(regions.map((g, i) => [g, REG_COL[i % REG_COL.length]]));
  const order = [...rows.filter(r => r.core).sort((a, b) => a.name.localeCompare(b.name)), ...rows.filter(r => !r.core).sort((a, b) => a.name.localeCompare(b.name))];
  return { rows, by3, regions, regCol, order, missing: ["debt", "curves", "holders", "bilateral"].filter(k => !Dd[k]) };
}
/* carry-stress score: mean percentile rank (0 = least strained, 1 = most) of five inputs, each ranked over every country
   that has it; missing inputs are skipped and n is shown. ≥ 60 Strained, 40–60 Watch, < 40 Comfortable; needs n ≥ 2. */
const SCORE_IN = [["int_rev", "interest / revenue", v => pc(v)], ["rmg", "r − g", v => sg(v, 2) + " pts"], ["gap", "fiscal gap", v => sg(v, 2) + " pts of GDP"],
  ["fpriv", "foreign private share", v => pc(v)], ["d10_1y", "1-year change in the 10Y", v => sg(v, 0) + " bp"]];
function scoreRows(rows) {
  for (const [k] of SCORE_IN) {
    const have = rows.filter(r => fin(r[k])).sort((a, b) => a[k] - b[k]), n = have.length;
    let i = 0;
    while (i < n) {
      let j = i; while (j + 1 < n && have[j + 1][k] === have[i][k]) j++;
      const p = n > 1 ? ((i + j) / 2) / (n - 1) : 0.5;
      for (let t = i; t <= j; t++) (have[t].pr ??= {})[k] = p;
      i = j + 1;
    }
  }
  for (const r of rows) {
    const ps = SCORE_IN.map(([k]) => r.pr?.[k]).filter(fin);
    r.n_score = ps.length;
    r.score = ps.length ? ps.reduce((a, b) => a + b, 0) / ps.length * 100 : null;
    r.bucket = ps.length >= 2 ? (r.score >= 60 ? "Strained" : r.score >= 40 ? "Watch" : "Comfortable") : null;
  }
}
const scoreTip = r => r.score == null ? "No score: fewer than one input." :
  `Carry-stress score ${nf(r.score, 0)} of 100 from ${r.n_score} of 5 inputs (each a percentile rank across all countries that have it; 100 = most strained) · `
  + SCORE_IN.map(([k, l, f]) => `${l}: ${fin(r[k]) ? f(r[k]) + " → " + nf(r.pr[k] * 100, 0) + "th pct" : "missing"}`).join(" · ")
  + (r.n_score < 2 ? " · fewer than 2 inputs, so no bucket." : "");

/* ---------------------------------------------------------------- state */
const S = {
  scope: LS.get("sov-scope") || "core", bucket: "all", real: LS.get("sov-real") === "1", ribbon: LS.get("sov-ribbon") || "all", dmode: LS.get("sov-dmode") || "pct",
  lastPage: null, lastC: null,
};
const curPage = () => { const p = hp().get("p"); return PIDS.includes(p) ? p : PIDS.includes(LS.get("sov-page")) ? LS.get("sov-page") : "overview"; };
const curC = () => { const c = (hp().get("c") || LS.get("sov-c") || "USA").toUpperCase(); return M?.by3?.[c] || hp().get("p") === "owners" ? c : "USA"; };
function hashFor(o) {
  const q = new URLSearchParams(); q.set("tab", "sovereign"); q.set("p", o.p || curPage());
  if (o.c) q.set("c", o.c); if (o.h) q.set("h", o.h);
  if (hp().get("fx") === "1") q.set("fx", "1");
  return "#" + q.toString();
}
let ROOT = null, H = null;
function go(hash) { if (location.hash === hash) draw(); else location.hash = hash; }
function scopeRows() {
  const all = M?.rows || [];
  if (S.scope === "all") return all;
  if (S.scope.startsWith("r:")) return all.filter(r => r.region === S.scope.slice(2));
  return all.filter(r => r.core);
}
const scopeName = () => S.scope === "all" ? "all countries" : S.scope.startsWith("r:") ? S.scope.slice(2) : "the core 22 markets";

/* ---------------------------------------------------------------- house table kit (app.js helpers) with a plain fallback */
const LOCAL_TBL = {};
function kit() {
  if (H && H.tableHTML && H.TBL) return H;
  return {
    TBL: LOCAL_TBL, cfBar: () => "", applyCF: (T, rows) => rows,
    sortRows: (rows, cols, st) => { const c = cols.find(x => x.k === st?.k); if (!c) return rows; const f = c.s || (r => r[c.k]); return rows.slice().sort((a, b) => { const x = f(a), y = f(b); if (x == null) return 1; if (y == null) return -1; return (typeof x === "number" ? x - y : String(x).localeCompare(String(y))) * (st.dir || 1); }); },
    tableHTML: (cols, rows) => `<div class="wrap"><table><thead><tr>${cols.map(c => `<th class="${c.l ? "l" : ""} nosort"${c.tip ? ` title="${esc(c.tip)}"` : ""}>${c.h}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${cols.map(c => `<td class="${c.l ? "l" : ""}">${c.f(r)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`,
  };
}
/* register a table with the house kit: sort + ▾ filters + cfBar; rerender redraws only this box */
function regTable(id, box, cols, rowsFn, o = {}) {
  const K = kit(), T = (K.TBL[id] ??= { cf: {} });
  T.sort ??= o.sort; T.cols = cols; T.rowsAll = rowsFn;
  T.rerender = () => {
    if (!box.isConnected) return;
    const all = T.rowsAll(), rows = K.sortRows(K.applyCF(T, all), T.cols, T.sort);
    let html = K.tableHTML(T.cols, rows, { id, sort: T.sort, rowKey: () => "", noBand: true });
    if (o.foot && rows.length) html = html.replace("</tbody></table>", `</tbody><tfoot>${o.foot(rows, T.cols, K === H)}</tfoot></table>`);   // total row, from the rows shown
    if (o.maxH) html = html.replace(`data-tbl="${id}"`, `data-tbl="${id}" data-fit="1" style="max-height:${o.maxH}px"`);
    box.innerHTML = K.cfBar(id) + html;
    if (o.after) o.after(rows, all);
  };
  T.rerender();
  return T;
}
/* number on a thin bar (bar width = value / max) */
const bar = (v, max, txt, col) => fin(v) ? `<span class="sov-b"><i style="width:${clamp(Math.abs(v) / (max || 1) * 100, 0, 100).toFixed(1)}%${col ? `;background:${col}` : ""}"></i><em>${txt}</em></span>` : NA;
const maxOf = (rows, k) => Math.max(1e-9, ...rows.map(r => r[k]).filter(fin).map(Math.abs));
const bkPill = (b, sc) => b ? `<span class="sov-bk ${BK[b][1]}"${sc ? ` title="${esc(sc)}"` : ""}>${b}</span>` : NA;
const nmCell = r => `<span class="sov-cn" data-nav="${hashFor({ p: "country", c: r.iso3 })}"><span class="mk">${esc(r.iso2 || r.iso3)}</span> <span class="nm" title="${esc(r.name)}">${esc(r.name)}</span></span>`;
const nb = (file, what) => `<div class="empty sov-nb">${what} — <b>${esc(file)}</b> not built yet.</div>`;
const how = (line, body) => `<div class="sov-explain"><span class="note">${line}</span><details class="sov-how"><summary>How to read</summary><div class="sov-howb">${body}</div></details></div>`;
const kpi = (label, val, unit, d, note, tip) => `<div class="kpi" title="${esc(tip)}"><div class="k">${label}</div><div class="v">${val}${unit && val !== "—" ? `<small>${unit}</small>` : ""}</div><div class="d">${d && d !== NA ? d : ""}${note ? `<span class="n">${note}</span>` : ""}</div></div>`;

/* ---------------------------------------------------------------- SVG kit (own charts; charts.js covers the time lines) */
const NS = "http://www.w3.org/2000/svg";
function sv(tag, a, p) { const e = document.createElementNS(NS, tag); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; }
function tx(p, x, y, s, cls, anchor = "start", a = {}) { const t = sv("text", { x, y, class: cls, "text-anchor": anchor, ...a }, p); t.textContent = s; return t; }
function frame(box, H_) {
  box.innerHTML = ""; box.classList.add("chartbox");
  const W = Math.max(300, Math.round(box.clientWidth || 600));
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H_}`, class: "chart sov-svg", width: "100%" }, box);
  const tip = document.createElement("div"); tip.className = "ctip"; box.appendChild(tip);
  return { svg, tip, W, H: H_ };
}
const lin = (d0, d1, r0, r1) => { const k = (r1 - r0) / ((d1 - d0) || 1); const f = v => r0 + (v - d0) * k; f.inv = p => d0 + (p - r0) / k; return f; };
function ticks(lo, hi, n = 5) {
  const span = (hi - lo) || 1, raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw))), nm = raw / mag;
  const step = (nm <= 1 ? 1 : nm <= 2 ? 2 : nm <= 2.5 ? 2.5 : nm <= 5 ? 5 : 10) * mag, out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toFixed(10));
  return out;
}
/* hover: any SVG element carrying data-ti shows tips[ti] in the chart's .ctip */
function wireTips(svg, box, tip, tips) {
  svg.addEventListener("mousemove", e => {
    const t = e.target.closest?.("[data-ti]");
    if (!t) { tip.style.display = "none"; return; }
    tip.innerHTML = tips[+t.dataset.ti]; tip.style.display = "block";
    const b = box.getBoundingClientRect();
    let x = e.clientX - b.left + 14, y = e.clientY - b.top + 12;
    if (x + tip.offsetWidth > b.width - 2) x = Math.max(0, e.clientX - b.left - tip.offsetWidth - 14);
    if (y + tip.offsetHeight > b.height - 2) y = Math.max(0, y - tip.offsetHeight - 24);
    tip.style.left = x + "px"; tip.style.top = y + "px";
  });
  svg.addEventListener("mouseleave", () => { tip.style.display = "none"; });
}
const trow = (col, k, v) => `<div>${col ? `<i style="background:${col}"></i>` : ""}${k}<span>${v}</span></div>`;
function legendDiv(box, items) {
  const lg = document.createElement("div"); lg.className = "legend";
  lg.innerHTML = items.map(i => `<span><i style="background:${i.hollow ? "transparent" : i.color};border:1.5px ${i.dash ? "dashed" : "solid"} ${i.color}"></i>${esc(i.name)}</span>`).join("");
  box.appendChild(lg);
}
/* horizontal bars, one row per country: label · bar · number on the bar's end. signed → bars grow both ways from 0. */
function hbars(box, o) {
  const rows = o.rows.filter(r => fin(r.v));
  if (!rows.length) { box.innerHTML = '<div class="empty">no data in this scope</div>'; return; }
  const rh = o.rowH || 17, padT = 4, padB = 18, Hh = padT + padB + rh * rows.length;
  const { svg, tip, W } = frame(box, Hh);
  const L = o.labelW || 112, R = 46;
  const vs = rows.map(r => r.v), lo = o.signed ? Math.min(0, ...vs) : 0, hi = Math.max(o.signed ? 0 : 1e-9, ...vs, ...(o.refs || []).map(r => r.v));
  const sx = lin(lo, hi, L + (o.signed ? 34 : 0), W - R), tips = [];
  for (const t of ticks(lo, hi, 5)) { sv("line", { x1: sx(t), x2: sx(t), y1: padT, y2: Hh - padB, class: t === 0 ? "c-zero" : "c-grid" }, svg); tx(svg, sx(t), Hh - 5, o.tick ? o.tick(t) : String(t), "c-ax", "middle"); }
  rows.forEach((r, i) => {
    const y = padT + i * rh, g = sv("g", { "data-ti": tips.length, "data-nav": r.nav || null, class: r.nav ? "sov-hit" : "" }, svg);
    tips.push(r.tip);
    sv("rect", { x: 0, y, width: W, height: rh, class: "sov-rowhit" }, g);
    tx(g, L - 6, y + rh / 2 + 3.5, r.label, "sov-lab", "end");
    const x0 = sx(0), x1 = sx(r.v);
    sv("rect", { x: Math.min(x0, x1), y: y + 3, width: Math.max(1, Math.abs(x1 - x0)), height: rh - 6, rx: 2, style: `fill:${r.color || "var(--blue)"};opacity:${r.op ?? 0.72}` }, g);
    const out = r.v >= 0 ? x1 + 4 : x1 - 4;
    tx(g, out, y + rh / 2 + 3.5, o.fmt(r.v), "sov-val", r.v >= 0 ? "start" : "end");
  });
  for (const ref of o.refs || []) {
    sv("line", { x1: sx(ref.v), x2: sx(ref.v), y1: padT, y2: Hh - padB, class: "sov-ref" }, svg);
    tx(svg, sx(ref.v) + 3, padT + 9, ref.label, "sov-reflab", "start");
  }
  wireTips(svg, box, tip, tips);
  if (o.legend) legendDiv(box, o.legend);
}
/* dumbbells: two values per row joined by a line; the gap is labelled at the right */
function dumbbells(box, o) {
  const rows = o.rows.filter(r => fin(r.a) && fin(r.b));
  if (!rows.length) { box.innerHTML = '<div class="empty">no data in this scope</div>'; return; }
  const rh = o.rowH || 17, padT = 4, padB = 18, Hh = padT + padB + rh * rows.length;
  const { svg, tip, W } = frame(box, Hh);
  const L = o.labelW || 112, R = 56;
  const vs = rows.flatMap(r => [r.a, r.b]), lo = Math.min(0, ...vs), hi = Math.max(...vs);
  const sx = lin(lo, hi + (hi - lo) * 0.03, L, W - R), tips = [];
  for (const t of ticks(lo, hi, 6)) { sv("line", { x1: sx(t), x2: sx(t), y1: padT, y2: Hh - padB, class: t === 0 ? "c-zero" : "c-grid" }, svg); tx(svg, sx(t), Hh - 5, o.tick(t), "c-ax", "middle"); }
  rows.forEach((r, i) => {
    const y = padT + i * rh + rh / 2, g = sv("g", { "data-ti": tips.length, "data-nav": r.nav || null, class: r.nav ? "sov-hit" : "" }, svg);
    tips.push(r.tip);
    sv("rect", { x: 0, y: y - rh / 2, width: W, height: rh, class: "sov-rowhit" }, g);
    tx(g, L - 6, y + 3.5, r.label, "sov-lab", "end");
    const up = r.b > r.a;
    sv("line", { x1: sx(r.a), x2: sx(r.b), y1: y, y2: y, style: `stroke:${up ? "var(--red)" : "var(--green)"};stroke-width:2.2;opacity:.45` }, g);
    sv("circle", { cx: sx(r.a), cy: y, r: 3.6, style: `fill:${o.aColor}` }, g);
    sv("circle", { cx: sx(r.b), cy: y, r: 3.6, style: `fill:${o.bColor}` }, g);
    tx(g, W - 4, y + 3.5, o.dfmt(r.b - r.a), "sov-val " + (up ? "neg" : "pos"), "end");
  });
  wireTips(svg, box, tip, tips);
  legendDiv(box, [{ name: o.aName, color: o.aColor }, { name: o.bName, color: o.bColor }]);
}
/* stacked areas over time; pct → shares of 100 */
function stackArea(box, o) {
  const xs = o.x.map(d => Date.parse(d + "T00:00:00Z")), n = xs.length;
  const layers = o.layers.filter(l => l.vals.some(fin));
  if (n < 2 || !layers.length) { box.innerHTML = `<div class="empty">${o.empty || "no history"}</div>`; return; }
  const Hh = o.height || 200, { svg, tip, W } = frame(box, Hh), P = { l: 50, r: 12, t: 10, b: 24 };
  const sums = xs.map((_, i) => layers.reduce((s, l) => s + (fin(l.vals[i]) ? l.vals[i] : 0), 0));
  const hi = o.pct ? 100 : Math.max(...sums) * 1.06;
  const sx = lin(xs[0], xs[n - 1], P.l, W - P.r), sy = lin(0, hi, Hh - P.b, P.t);
  for (const t of ticks(0, hi, 4)) { sv("line", { x1: P.l, x2: W - P.r, y1: sy(t), y2: sy(t), class: "c-grid" }, svg); tx(svg, P.l - 6, sy(t) + 3, o.yFmt(t), "c-ax", "end"); }
  const y0 = new Date(xs[0]).getUTCFullYear(), y1 = new Date(xs[n - 1]).getUTCFullYear(), stepY = Math.max(1, Math.ceil((y1 - y0) / 7));
  for (let y = y0 + 1; y <= y1; y += stepY) { const t = Date.UTC(y, 0, 1); if (t < xs[0] || t > xs[n - 1]) continue; tx(svg, sx(t), Hh - 7, String(y), "c-ax", "middle"); sv("line", { x1: sx(t), x2: sx(t), y1: Hh - P.b, y2: Hh - P.b + 4, class: "c-grid" }, svg); }
  const cum = xs.map(() => 0);
  for (const l of layers) {
    const top = xs.map((_, i) => cum[i] + (fin(l.vals[i]) ? l.vals[i] : 0));
    const d = "M" + xs.map((x, i) => `${sx(x).toFixed(1)} ${sy(top[i]).toFixed(1)}`).join("L") + "L" + xs.map((x, i) => `${sx(x).toFixed(1)} ${sy(cum[i]).toFixed(1)}`).reverse().join("L") + "Z";
    sv("path", { d, style: `fill:${l.color};opacity:.78;stroke:var(--panel);stroke-width:.6` }, svg);
    top.forEach((v, i) => { cum[i] = v; });
  }
  const hl = sv("line", { y1: P.t, y2: Hh - P.b, class: "c-hl", style: "display:none" }, svg);
  svg.addEventListener("mousemove", e => {
    const r = svg.getBoundingClientRect(), k = W / (r.width || W), mx = (e.clientX - r.left) * k;
    if (mx < P.l || mx > W - P.r) { tip.style.display = "none"; hl.style.display = "none"; return; }
    const t = sx.inv(mx); let i = 0; for (let j = 1; j < n; j++) if (Math.abs(xs[j] - t) < Math.abs(xs[i] - t)) i = j;
    hl.setAttribute("x1", sx(xs[i])); hl.setAttribute("x2", sx(xs[i])); hl.style.display = "";
    tip.innerHTML = `<b>${esc(o.label ? o.label(i) : o.x[i])}</b>` + layers.slice().reverse().map(l => trow(l.color, esc(l.name), fin(l.vals[i]) ? o.vFmt(l.vals[i], sums[i]) : "—")).join("") + (o.pct ? "" : trow("", "total", o.vFmt(sums[i], sums[i])));
    tip.style.display = "block";
    const b = box.getBoundingClientRect(); let x = e.clientX - b.left + 14; if (x + tip.offsetWidth > b.width - 2) x = Math.max(0, e.clientX - b.left - tip.offsetWidth - 14);
    tip.style.left = x + "px"; tip.style.top = "6px";
  });
  svg.addEventListener("mouseleave", () => { tip.style.display = "none"; hl.style.display = "none"; });
  legendDiv(box, layers.map(l => ({ name: l.name, color: l.color })));
}
/* scatter with a text label beside every point (ISO2), radius and colour per point */
function labelScatter(box, o) {
  const pts = o.points.filter(p => fin(p.x) && fin(p.y));
  if (!pts.length) { box.innerHTML = '<div class="empty">no points</div>'; return; }
  const Hh = o.height || 300, { svg, tip, W } = frame(box, Hh), P = { l: 46, r: 16, t: 12, b: 30 };
  const xs = pts.map(p => p.x), ys = pts.map(p => p.y);
  const xl = Math.min(0, ...xs), xh = Math.max(...xs) * 1.06, ylo = Math.min(...ys), yhi = Math.max(...ys), yp = (yhi - ylo) * 0.08 || 0.5;
  const sx = lin(xl, xh, P.l, W - P.r), sy = lin(Math.min(0, ylo - yp), yhi + yp, Hh - P.b, P.t), tips = [];
  for (const t of ticks(Math.min(0, ylo - yp), yhi + yp, 5)) { sv("line", { x1: P.l, x2: W - P.r, y1: sy(t), y2: sy(t), class: t === 0 ? "c-zero" : "c-grid" }, svg); tx(svg, P.l - 6, sy(t) + 3, o.yFmt(t), "c-ax", "end"); }
  for (const t of ticks(xl, xh, 8)) { sv("line", { x1: sx(t), x2: sx(t), y1: Hh - P.b, y2: Hh - P.b + 4, class: "c-grid" }, svg); tx(svg, sx(t), Hh - 12, o.xFmt(t), "c-ax", "middle"); }
  tx(svg, W - P.r, Hh - P.b - 5, o.xLabel, "c-lab", "end"); tx(svg, P.l + 4, P.t + 4, o.yLabel, "c-lab", "start");
  pts.slice().sort((a, b) => b.r - a.r).forEach(p => {
    const g = sv("g", { "data-ti": tips.length, "data-nav": p.nav || null, class: "sov-hit" }, svg); tips.push(p.tip);
    sv("circle", { cx: sx(p.x), cy: sy(p.y), r: p.r, style: `fill:${p.color};opacity:.55;stroke:${p.color};stroke-width:1` }, g);
    tx(g, sx(p.x) + p.r + 2, sy(p.y) + 3.5, p.label, "sov-plab", "start");
  });
  wireTips(svg, box, tip, tips);
  if (o.legend) legendDiv(box, o.legend);
}
/* the curve today (solid) and a year ago (dashed), Δ bp over each tenor */
function curveChart(box, pts) {
  const p = pts.filter(q => fin(q.now));
  if (p.length < 2) { box.innerHTML = '<div class="empty">no market curve for this country</div>'; return; }
  const Hh = 200, { svg, tip, W } = frame(box, Hh), P = { l: 44, r: 14, t: 18, b: 24 };
  const vs = p.flatMap(q => [q.now, q.ago].filter(fin)), lo = Math.min(...vs), hi = Math.max(...vs), pad = (hi - lo) * 0.12 || 0.2;
  const sx = lin(-0.4, p.length - 0.6, P.l, W - P.r), sy = lin(lo - pad, hi + pad, Hh - P.b, P.t), tips = [];
  for (const t of ticks(lo - pad, hi + pad, 4)) { sv("line", { x1: P.l, x2: W - P.r, y1: sy(t), y2: sy(t), class: "c-grid" }, svg); tx(svg, P.l - 6, sy(t) + 3, nf(t, 2) + "%", "c-ax", "end"); }
  p.forEach((q, i) => tx(svg, sx(i), Hh - 7, q.l, "c-ax", "middle"));
  const path = k => p.map((q, i) => fin(q[k]) ? `${sx(i).toFixed(1)} ${sy(q[k]).toFixed(1)}` : null).filter(Boolean).map((s, i) => (i ? "L" : "M") + s).join("");
  sv("path", { d: path("ago"), style: "fill:none;stroke:var(--orange);stroke-width:1.5;stroke-dasharray:5 4" }, svg);
  sv("path", { d: path("now"), style: "fill:none;stroke:var(--blue);stroke-width:2" }, svg);
  p.forEach((q, i) => {
    const g = sv("g", { "data-ti": tips.length }, svg);
    tips.push(`<b>${q.l} · ${esc(q.name)}</b>` + trow("var(--blue)", "today", yl(q.now)) + trow("var(--orange)", "a year ago", yl(q.ago)) + trow("", "change", fin(q.d) ? sg(q.d, 0) + " bp" : "—") + (q.suspect ? trow("", "⚠", "flagged as a possible bad print") : ""));
    sv("circle", { cx: sx(i), cy: sy(q.now), r: 3.6, style: "fill:var(--blue)" }, g);
    if (fin(q.ago)) sv("circle", { cx: sx(i), cy: sy(q.ago), r: 2.6, style: "fill:var(--panel);stroke:var(--orange);stroke-width:1.3" }, g);
    sv("rect", { x: sx(i) - 14, y: P.t - 14, width: 28, height: Hh - P.t - P.b + 14, style: "fill:transparent" }, g);
    if (fin(q.d)) tx(g, sx(i), Math.min(sy(q.now), fin(q.ago) ? sy(q.ago) : 1e9) - 7, sg(q.d, 0), "sov-dlab " + (q.d > 0 ? "neg" : q.d < 0 ? "pos" : ""), "middle");
  });
  wireTips(svg, box, tip, tips);
  legendDiv(box, [{ name: "today", color: "var(--blue)" }, { name: "a year ago", color: "var(--orange)", dash: true }, { name: "labels: change, bp", color: "var(--text)", hollow: true }]);
}
/* vertical bars over months (US interest bill) */
function vbars(box, cats, vals, fmt, color) {
  const n = cats.length; if (!n) { box.innerHTML = ""; return; }
  const Hh = 92, { svg, tip, W } = frame(box, Hh), P = { l: 40, r: 6, t: 8, b: 18 };
  const hi = Math.max(...vals.filter(fin), 1e-9) * 1.08, sy = lin(0, hi, Hh - P.b, P.t), slot = (W - P.l - P.r) / n, tips = [];
  for (const t of ticks(0, hi, 3)) { sv("line", { x1: P.l, x2: W - P.r, y1: sy(t), y2: sy(t), class: "c-grid" }, svg); tx(svg, P.l - 5, sy(t) + 3, fmt(t), "c-ax", "end"); }
  cats.forEach((c, i) => {
    if (!fin(vals[i])) return;
    const g = sv("g", { "data-ti": tips.length }, svg); tips.push(`<b>${esc(c)}</b>` + trow(color, "interest", fmt(vals[i])));
    sv("rect", { x: P.l + slot * i + slot * 0.15, y: sy(vals[i]), width: slot * 0.7, height: sy(0) - sy(vals[i]), style: `fill:${color};opacity:.75` }, g);
    if (i % Math.ceil(n / 8) === 0) tx(svg, P.l + slot * (i + 0.5), Hh - 5, c, "c-ax", "middle");
  });
  wireTips(svg, box, tip, tips);
}
/* who owns whom: holders (left) → issuers (right), ribbons sized by $ held */
function ribbon(box, edges, sel) {
  if (!edges.length) { box.innerHTML = '<div class="empty">no edges</div>'; return; }
  const tot = edges.reduce((s, e) => s + e.usd_bn, 0);
  const side = key => { const m = new Map(); edges.forEach(e => m.set(e[key], (m.get(e[key]) || 0) + e.usd_bn)); return [...m.entries()].sort((a, b) => b[1] - a[1]); };
  const hs = side("holder"), is = side("issuer"), Hh = Math.max(260, Math.max(hs.length, is.length) * 24 + 20);
  const { svg, tip, W } = frame(box, Hh), gap = 5, padY = 8, bw = 11, L = 150, R = W - 150;
  const k = (Hh - padY * 2 - gap * (Math.max(hs.length, is.length) - 1)) / tot;
  const place = (list, n) => { let y = padY + (Math.max(hs.length, is.length) - n) * gap / 2; const m = new Map(); list.forEach(([key, v]) => { m.set(key, { y, h: v * k, v, cur: y }); y += v * k + gap; }); return m; };
  const HP_ = place(hs, hs.length), IP = place(is, is.length), tips = [];
  const icol = new Map(is.map(([key], i) => [key, REG_COL[i % REG_COL.length]]));
  const order = edges.slice().sort((a, b) => [...IP.keys()].indexOf(a.issuer) - [...IP.keys()].indexOf(b.issuer) || b.usd_bn - a.usd_bn);
  order.forEach(e => { const a = HP_.get(e.holder); e._ya = a.cur; a.cur += e.usd_bn * k; });
  edges.slice().sort((a, b) => [...HP_.keys()].indexOf(a.holder) - [...HP_.keys()].indexOf(b.holder)).forEach(e => { const b = IP.get(e.issuer); e._yb = b.cur; b.cur += e.usd_bn * k; });
  const x1 = L + bw, x2 = R, xm = (x1 + x2) / 2;
  for (const e of edges) {
    const h = e.usd_bn * k, on = (sel.c && e.issuer === sel.c) || (sel.h && e.holder === sel.h);
    const d = `M${x1} ${e._ya}C${xm} ${e._ya} ${xm} ${e._yb} ${x2} ${e._yb}L${x2} ${e._yb + h}C${xm} ${e._yb + h} ${xm} ${e._ya + h} ${x1} ${e._ya + h}Z`;
    sv("path", { d, "data-ti": tips.length, "data-nav": hashFor({ p: "owners", c: e.issuer, h: e.holder }), class: "sov-hit", style: `fill:${icol.get(e.issuer)};opacity:${on ? 0.62 : 0.26}` }, svg);
    tips.push(`<b>${esc(nameOf(e.holder))} → ${esc(nameOf(e.issuer))}</b>` + trow(icol.get(e.issuer), "held", usd(e.usd_bn)) + (e.parts || [e]).map(x => trow("", esc(`${srcL(x.source)} · ${x.period || ""}`), esc(instrL(x.instrument)) + (e.parts?.length > 1 ? " " + usd(x.usd_bn) : ""))).join(""));
  }
  for (const [key, p] of HP_) {
    sv("rect", { x: L, y: p.y, width: bw, height: Math.max(1, p.h), rx: 2, style: `fill:${sel.h === key ? "var(--accent)" : "var(--blue)"}` }, svg);
    const g = sv("g", { "data-nav": hashFor({ p: "owners", c: sel.c, h: key }), class: "sov-hit" }, svg);
    tx(g, L - 6, p.y + p.h / 2 + 3.5, `${nameOf(key)} ${usd(p.v)}`, "sov-lab", "end");
  }
  for (const [key, p] of IP) {
    sv("rect", { x: R, y: p.y, width: bw, height: Math.max(1, p.h), rx: 2, style: `fill:${icol.get(key)}` }, svg);
    const g = sv("g", { "data-nav": hashFor({ p: "owners", c: key, h: sel.h }), class: "sov-hit" }, svg);
    tx(g, R + bw + 6, p.y + p.h / 2 + 3.5, `${nameOf(key)} ${usd(p.v)}`, "sov-lab", "start");
  }
  wireTips(svg, box, tip, tips);
}
const safe = (label, f) => { try { f(); } catch (e) { console.error("Sovereign · " + label, e); } };
const yearPts = (c, k, y0, y1) => years(c, k).filter(y => y >= y0 && y <= y1).map(y => [`${y}-07-01`, at(c, k, y)]);

/* ================================================================ OVERVIEW */
function rank(rows, k, dir = -1, abs = false) { return rows.filter(r => fin(r[k])).sort((a, b) => ((abs ? Math.abs(b[k]) - Math.abs(a[k]) : (b[k] - a[k]) * -dir))).slice(0, 3); }
function vchip(r, val, brief) { return `<button class="chip sov-vchip" data-nav="${hashFor({ p: "country", c: r.iso3 })}" title="${esc(brief)}">${esc(r.name)} <b>${val}</b></button>`; }
const briefOf = r => `${r.name} — debt ${pc(r.debt_gdp)} of GDP (${usd(r.debt_usd)}) · interest ${pc(r.int_gdp, 2)} of GDP, ${pc(r.int_rev)} of revenue · effective rate ${yl(r.eff)} · 10Y ${yl(r.y10)} · foreign holders ${pc(r.foreign)} · stress ${r.bucket || "—"} (${fin(r.score) ? nf(r.score, 0) : "—"}). Click for the country page.`;
function verdictHTML(rows) {
  const cnt = Object.fromEntries(BUCKETS.map(([b]) => [b, rows.filter(r => r.bucket === b).length]));
  const tot = rows.reduce((s, r) => s + (fin(r.debt_usd) ? r.debt_usd : 0), 0), world = D.debt?.world?.total_debt_usd_bn;
  const big = rows.filter(r => fin(r.debt_usd)).sort((a, b) => b.debt_usd - a.debt_usd).slice(0, 3);
  const strained = rows.filter(r => r.bucket === "Strained").sort((a, b) => b.score - a.score).slice(0, 3).map(r => r.name);
  const lead = `Of ${rows.length} governments in ${esc(scopeName())}, ${cnt.Strained} look strained on carry stress${strained.length ? ` (worst ${esc(strained.join(", "))})` : ""}, ${cnt.Watch} are on watch and ${cnt.Comfortable} look comfortable. `
    + `Together they owe ${usd(tot)}${fin(world) && S.scope !== "all" ? `, ${pc(tot / world * 100, 0)} of the ${usd(world)} owed by all ${D.debt?.world?.n || M.rows.length} countries` : ""}; the largest borrowers are ${big.map(r => `${esc(r.name)} ${usd(r.debt_usd)}`).join(", ")}.`;
  const l1 = rank(rows, "int_pp").map(r => vchip(r, sg(r.int_pp, 2) + " pp", `${r.name}: interest bill ${pc(r.int_gdp, 2)} of GDP in ${r.int_y}, ${sg(r.int_pp, 2)} pts of GDP on the year · ${pc(r.int_rev)} of revenue · effective rate ${yl(r.eff)} vs 10Y ${yl(r.y10)} (wedge ${fin(r.wedge) ? sg(r.wedge, 0) + " bp" : "—"}).`)).join("");
  const l2 = rank(rows, "foreign").map(r => vchip(r, pc(r.foreign, 0), `${r.name}: foreign holders own ${pc(r.foreign)} of the debt${fin(r.fpriv) ? `, of which ${pc(r.fpriv)} ${r.fpriv_basis}` : ""} · central bank ${pc(r.cb)}${fin(r.h?.yoy?.foreign_pp) ? ` · foreign share ${sg(r.h.yoy.foreign_pp, 1)} pts on the year` : ""} · ${r.h?.source || ""}.`)).join("");
  const l3 = rank(rows, "d10_1y", -1, true).map(r => vchip(r, sg(r.d10_1y, 0) + " bp", `${r.name}: 10Y ${yl(r.y10)}, ${sg(r.d10_1y, 0)} bp over a year (1M ${fin(r.d10_1m) ? sg(r.d10_1m, 0) : "—"} bp, 3M ${fin(r.d10_3m) ? sg(r.d10_3m, 0) : "—"} bp) · 2s10s ${fin(r.s2s10) ? sg(r.s2s10, 0) + " bp" : "—"} · real 10Y ${yl(r.real10)}.`)).join("");
  const asof = [D.debt?.meta?.as_of && `debt ${D.debt.meta.as_of}`, D.curves?.meta?.as_of && `curves ${D.curves.meta.as_of}`, D.holders?.meta?.as_of && `holders ${D.holders.meta.as_of}`].filter(Boolean).join(" · ");
  return `<div class="verdict sov-verdict">
    <div class="vrow">${BUCKETS.map(([b, cls]) => `<span class="sov-bk ${cls}" title="${esc(BUCKET_TIP[b])}">${cnt[b]} ${b}</span>`).join("")}<span class="mut sov-asof">${esc(asof)}</span></div>
    <h1>${lead}</h1>
    <div class="sov-vl">
      <div><span class="sov-vk" title="Largest one-year rise in the interest bill as a share of GDP (latest actual year vs the year before).">Carrying cost rising fastest</span>${l1 || NA}</div>
      <div><span class="sov-vk" title="Highest share of the debt held by non-residents (official + banks + non-banks). Foreign private money is the first to sell; foreign official money moves with reserves and FX policy.">Most dependent on foreign buyers</span>${l2 || NA}</div>
      <div><span class="sov-vk" title="Largest one-year move in the 10-year benchmark yield, either way (TradingView government benchmarks).">Curve moved most (10Y, 1 year)</span>${l3 || NA}</div>
    </div>
    <p class="method">Carry-stress score = average percentile rank, across every country that has the input, of interest ÷ revenue, r − g, fiscal gap, the foreign private share and the 1-year change in the 10Y; ≥ 60 Strained, 40–60 Watch, below 40 Comfortable (at least 2 of 5 inputs). It ranks pressure, it does not forecast default.</p>
  </div>`;
}
const BUCKET_TIP = {
  Comfortable: "Score below 40: the interest bill, debt dynamics, foreign fast money and the 10Y move all sit in the calmer part of the distribution.",
  Watch: "Score 40–60: middle of the pack on carry stress — one or two inputs are in the strained half.",
  Strained: "Score 60 or more: most inputs rank in the strained part of the distribution (dear interest bill, r above g, a fiscal gap, foreign private holders, rising 10Y).",
};
const OV_TIP = {
  name: "Government (ISO code · name). Click a row for its country page.",
  region: "Region as grouped by the IMF country list.",
  bucket: "Carry-stress bucket from the score: Comfortable < 40 ≤ Watch < 60 ≤ Strained. Needs at least 2 of the 5 inputs.",
  score: "Carry-stress score 0–100: the average percentile rank of interest ÷ revenue, r − g, fiscal gap, foreign private share and the 1-year change in the 10Y. Hover a cell for the breakdown.",
  debt_gdp: "General government gross debt, % of GDP, latest actual year (IMF WEO).",
  debt_usd: "Gross debt in US dollars (debt % of GDP × GDP in $), latest actual year.",
  d_pp: "One-year change in debt / GDP, percentage points (latest actual year vs the year before). Red = debt rising faster than the economy.",
  d_pct: "One-year growth of the debt stock in local currency, % (US-dollar growth on hover is distorted by FX).",
  int_gdp: "Interest paid by general government, % of GDP (IMF 'ie', or primary balance − overall balance where 'ie' is missing).",
  int_usd: "Interest paid by general government in US dollars, bn (interest % of GDP × GDP in US dollars, latest actual year). The raw bill before any ratio: set it against Debt $ for the average rate the stock carries, and against the total row for each government's share of the whole bill.",
  rev_gdp: "General government revenue, % of GDP (IMF Fiscal Monitor, latest actual year): income from ALL sources, not just tax — taxes, social contributions, grants, and other revenue such as dividends from state companies, oil and mining royalties, interest, rents and fees — across central, state, local and social-security budgets. Borrowing and asset sales are not revenue. It is the base the interest bill is paid from and the denominator of Int % rev: a thin base (20% of GDP) turns the same bill into a much larger share of revenue than a wide one (40%). Norway's ~59% carries petroleum income; the US ~30% is federal plus state and local.",
  int_rev: "Interest paid ÷ general government revenue (all sources — see Rev %GDP), %. Rating agencies read 10–15% and above as strain: that much of every tax dollar goes to creditors before any service is paid for.",
  eff: "Effective interest rate on the stock: interest paid ÷ last year's debt (× (1 + nominal growth), in local terms). What the government pays on average across all its old and new bonds.",
  y10: "10-year benchmark government yield today (TradingView, Cockpit store) — what new long debt costs.",
  wedge: "10Y minus the effective rate, bp. Positive = new debt costs more than the average old debt, so the interest bill rises as old bonds roll over; this is the forward interest bill.",
  rmg: "r − g: effective rate minus nominal GDP growth, percentage points. Above zero, debt / GDP rises on its own unless the budget runs a primary surplus.",
  gap: "Fiscal gap: the primary balance that would hold debt / GDP flat, minus the actual primary balance, pts of GDP. Positive = the budget needs to tighten by that much to stop debt / GDP rising.",
  foreign: "Share of the debt held by non-residents (official + banks + non-banks), %.",
  cb: "Share held by the domestic central bank (QE holdings), %: price-insensitive while it holds, a seller under QT.",
  s2s10: "Curve slope: 10Y minus 2Y, bp. Negative = inverted (the market expects policy-rate cuts).",
  d10_1y: "Change in the 10Y over one year, bp. Red = yields up (new debt dearer).",
};
function ovCols(rows) {
  const mx = k => maxOf(rows, k);
  const mD = mx("debt_gdp"), mU = mx("debt_usd"), mR = mx("int_rev"), mI = mx("int_usd"), mV = Math.max(50, mx("rev_gdp")), mF = Math.max(100 * 0.5, mx("foreign")), mC = Math.max(50, mx("cb"));
  return [
    { k: "name", h: "Country", l: true, g: true, f: nmCell, s: r => r.name, tip: OV_TIP.name },
    { k: "region", h: "Region", l: true, f: r => `<span class="sec">${esc(r.region)}</span>`, s: r => r.region, tip: OV_TIP.region },
    { k: "bucket", h: "Stress", l: true, f: r => bkPill(r.bucket, scoreTip(r)), s: r => (r.bucket ? ["Comfortable", "Watch", "Strained"].indexOf(r.bucket) : null), fv: r => r.bucket, tip: OV_TIP.bucket },
    { k: "score", h: "Score", f: r => fin(r.score) ? `<span class="sov-sc" title="${esc(scoreTip(r))}">${bar(r.score, 100, nf(r.score, 0), BK[r.bucket]?.[2])}<small>${r.n_score}/5</small></span>` : NA, tip: OV_TIP.score },
    { k: "debt_gdp", h: "Debt %GDP", gate: "size", gateLabel: "Stock", gateTip: "How big the debt is and how fast it grew.", f: r => bar(r.debt_gdp, mD, pc(r.debt_gdp)), tip: OV_TIP.debt_gdp },
    { k: "debt_usd", h: "Debt $", f: r => bar(r.debt_usd, mU, usd(r.debt_usd), "var(--violet)"), tip: OV_TIP.debt_usd },
    { k: "d_pp", h: "Δ pp", f: r => stress(r.d_pp, 1), tip: OV_TIP.d_pp },
    { k: "d_pct", h: "Δ %", f: r => fin(r.d_pct) ? `<span title="${esc(`local currency ${sg(r.d_pct, 1)}% · in US dollars ${fin(r.d_pct_usd) ? sg(r.d_pct_usd, 1) + "%" : "—"}`)}">${stress(r.d_pct, 1, "%")}</span>` : NA, tip: OV_TIP.d_pct },
    { k: "int_gdp", h: "Int %GDP", gate: "rate", gateLabel: "Cost", gateTip: "What the debt costs now and what new debt costs.", f: r => cell(r.int_gdp, v => `<span title="${esc(`year ${r.int_y} · ${usd(r.int_usd)} · basis: ${basisL(r.c)}`)}">${nf(v, 2)}%</span>${yrTag(r.int_y, r.la)}`), tip: OV_TIP.int_gdp },
    { k: "int_usd", h: "Int $", f: r => bar(r.int_usd, mI, usd(r.int_usd), "var(--violet)") + (fin(r.int_usd) ? yrTag(r.int_y, r.la) : ""), tip: OV_TIP.int_usd },
    { k: "rev_gdp", h: "Rev %GDP", f: r => bar(r.rev_gdp, mV, pc(r.rev_gdp)) + (fin(r.rev_gdp) ? yrTag(r.rev_y, r.la) : ""), tip: OV_TIP.rev_gdp },
    { k: "int_rev", h: "Int %rev", f: r => bar(r.int_rev, mR, pc(r.int_rev), r.int_rev >= 15 ? "var(--red)" : r.int_rev >= 10 ? "var(--amber)" : null) + (fin(r.int_rev) ? yrTag(r.int_y, r.la) : ""), tip: OV_TIP.int_rev },
    { k: "eff", h: "Eff. rate", f: r => cell(r.eff, yl) + (fin(r.eff) ? yrTag(r.eff_y, r.la) : ""), tip: OV_TIP.eff },
    { k: "y10", h: "10Y", f: r => cell(r.y10, yl), tip: OV_TIP.y10 },
    { k: "wedge", h: "Wedge bp", f: r => stress(r.wedge, 0), tip: OV_TIP.wedge },
    { k: "rmg", h: "r − g", gate: "val", gateLabel: "Dynamics", gateTip: "Does debt / GDP rise on its own, and how far is the budget from holding it flat?", f: r => stress(r.rmg, 2), tip: OV_TIP.rmg },
    { k: "gap", h: "Fiscal gap", f: r => stress(r.gap, 2), tip: OV_TIP.gap },
    { k: "foreign", h: "Foreign %", gate: "eq", gateLabel: "Holders", gateTip: "Who holds the debt: foreigners vs the central bank.", f: r => bar(r.foreign, mF, pc(r.foreign), "var(--orange)"), tip: OV_TIP.foreign },
    { k: "cb", h: "CB %", f: r => bar(r.cb, mC, pc(r.cb), "var(--violet)"), tip: OV_TIP.cb },
    { k: "s2s10", h: "2s10s", gate: "spr", gateLabel: "Curve", gateTip: "Shape of the government curve and its 1-year move.", f: r => cell(r.s2s10, v => sg(v, 0)), tip: OV_TIP.s2s10 },
    { k: "d10_1y", h: "Δ10Y 1Y", f: r => stress(r.d10_1y, 0), tip: OV_TIP.d10_1y },
  ];
}
/* total row: the rows shown solved as one government — sums for dollars, sum ÷ sum for ratios, debt-weighted means for rates and shares */
const FOOT_F = { debt_gdp: v => pc(v), debt_usd: usd, d_pp: v => stress(v, 1), d_pct: v => stress(v, 1, "%"), int_gdp: v => nf(v, 2) + "%", int_usd: usd, rev_gdp: v => pc(v), int_rev: v => pc(v),
  eff: yl, y10: yl, wedge: v => stress(v, 0), rmg: v => stress(v, 2), gap: v => stress(v, 2), foreign: v => pc(v), cb: v => pc(v), s2s10: v => sg(v, 0), d10_1y: v => stress(v, 0), score: v => nf(v, 0) };
function ovTotals(rows) {
  const t = { N: rows.length };
  const put = (k, v, n, how) => { if (fin(v)) t[k] = { v, n, how }; };
  const sum = k => { let s = 0, n = 0; for (const r of rows) if (fin(r[k])) { s += r[k]; n++; } return { s, n }; };
  const ratio = (num, den, k, how) => { let a = 0, b = 0, n = 0; for (const r of rows) if (fin(r[num]) && fin(r[den])) { a += r[num]; b += r[den]; n++; } if (b) put(k, a / b * 100, n, how); };
  const wmean = (k, how) => { let a = 0, b = 0, n = 0; for (const r of rows) if (fin(r[k]) && fin(r.debt_usd) && r.debt_usd > 0) { a += r[k] * r.debt_usd; b += r.debt_usd; n++; } if (b) put(k, a / b, n, how); };
  const du = sum("debt_usd"); put("debt_usd", du.s, du.n, "sum of the debt stocks");
  ratio("debt_usd", "gdp_usd", "debt_gdp", "total debt ÷ total GDP, in US dollars");
  const iu = sum("int_usd"); put("int_usd", iu.s, iu.n, "sum of the interest bills");
  ratio("int_usd", "gdp_usd", "int_gdp", "total interest ÷ total GDP of the governments with interest data");
  let rv = 0, rvg = 0, rn = 0, ir = 0, irv = 0, irn = 0;                                  // revenue in dollars, then interest ÷ revenue where both exist
  for (const r of rows) if (fin(r.rev_gdp) && fin(r.gdp_usd)) { const rd = r.rev_gdp * r.gdp_usd / 100; rv += rd; rvg += r.gdp_usd; rn++; if (fin(r.int_usd)) { ir += r.int_usd; irv += rd; irn++; } }
  if (rvg) put("rev_gdp", rv / rvg * 100, rn, "total revenue ÷ total GDP");
  if (irv) put("int_rev", ir / irv * 100, irn, "total interest ÷ total revenue of the governments with both");
  let d1 = 0, g1 = 0, d0 = 0, g0 = 0, dn = 0;                                             // one-year change of the aggregate, in US dollars
  for (const r of rows) {
    if (!r.c || !fin(r.la)) continue;
    const a = at(r.c, "debt_usd_bn", r.la), b = at(r.c, "gdp_usd_bn", r.la), a0 = at(r.c, "debt_usd_bn", r.la - 1), b0 = at(r.c, "gdp_usd_bn", r.la - 1);
    if (fin(a) && fin(b) && fin(a0) && fin(b0) && a0 > 0 && b0 > 0) { d1 += a; g1 += b; d0 += a0; g0 += b0; dn++; }
  }
  if (g1 && g0) put("d_pp", (d1 / g1 - d0 / g0) * 100, dn, "aggregate debt ÷ GDP, latest actual year minus the year before, in US dollars");
  if (d0) put("d_pct", (d1 / d0 - 1) * 100, dn, "growth of the total debt stock in US dollars (country rows show local currency)");
  for (const [k, how] of [["eff", "debt-weighted mean effective rate"], ["y10", "debt-weighted mean 10Y yield"], ["wedge", "debt-weighted mean wedge"], ["rmg", "debt-weighted mean r − g"], ["gap", "debt-weighted mean fiscal gap"],
    ["foreign", "debt-weighted mean foreign share"], ["cb", "debt-weighted mean central-bank share"], ["s2s10", "debt-weighted mean 2s10s"], ["d10_1y", "debt-weighted mean 1-year change in the 10Y"], ["score", "debt-weighted mean carry-stress score"]]) wmean(k, how);
  return t;
}
function ovFoot(rows, cols, fill) {
  const t = ovTotals(rows), N = t.N, cnt = { Strained: 0, Watch: 0, Comfortable: 0 };
  rows.forEach(r => { if (r.bucket) cnt[r.bucket]++; });
  const cellOf = c => {
    if (c.k === "name") return `<span class="sov-cn"><span class="mk">Σ</span> <span class="nm">Total</span> <span class="mut">${N} shown</span></span>`;
    if (c.k === "region") return `<span class="sec">${esc(scopeName())}</span>`;
    if (c.k === "bucket") return ["Strained", "Watch", "Comfortable"].filter(b => cnt[b]).map(b => `<span class="sov-bk ${BK[b][1]}" title="${cnt[b]} ${b}">${cnt[b]}</span>`).join(" ") || NA;
    const x = t[c.k], f = FOOT_F[c.k];
    if (!x || !f) return NA;
    const part = x.n < N ? `${x.n} of ${N} governments have the data` : "";
    return `<span title="${esc(x.how + (part ? " · " + part : ""))}">${f(x.v)}</span>${part ? `<sup class="sov-yr" title="${esc(part)}">${x.n}/${N}</sup>` : ""}`;
  };
  return `<tr class="sov-tot" title="The rows shown, solved as one government: sums for dollars, sum ÷ sum for ratios, debt-weighted means for rates and shares. Header filters and the stress chips change it.">`
    + cols.map(c => `<td class="${[c.l ? "l" : "", c.gate ? `gate-start gate-${c.gate}` : ""].filter(Boolean).join(" ")}">${cellOf(c)}</td>`).join("") + (fill ? '<td class="fill"></td>' : "") + "</tr>";
}
function scopeChips(counts) {
  const rows = M.rows, core = rows.filter(r => r.core).length;
  const opts = [["core", `Core 22 <span class="dim">${core}</span>`, "The 22 markets the Cockpit covers."], ["all", `All countries <span class="dim">${rows.length}</span>`, "Every country in the IMF set."],
    ...M.regions.map(g => [`r:${g}`, `${esc(g)} <span class="dim">${rows.filter(r => r.region === g).length}</span>`, `Countries in ${g}.`])];
  return `<span class="sov-lbl">Scope</span>${opts.map(([v, l, t]) => `<button class="chip${S.scope === v ? " on" : ""}" data-ss="${esc(v)}" title="${esc(t)}">${l}</button>`).join("")}`;
}
function pageOverview(body) {
  const rows = scopeRows(), inB = r => S.bucket === "all" || r.bucket === S.bucket;
  if (!M.rows.length) { body.innerHTML = nb("debt.json", "The ranked matrix"); return; }
  const bchips = [["all", `All <span class="dim">${rows.length}</span>`], ...BUCKETS.map(([b]) => [b, `${b} <span class="dim">${rows.filter(r => r.bucket === b).length}</span>`])]
    .map(([v, l]) => `<button class="chip${S.bucket === v ? " on" : ""}" data-sb="${esc(v)}"${BUCKET_TIP[v] ? ` title="${esc(BUCKET_TIP[v])}"` : ""}>${l}</button>`).join("");
  body.innerHTML = verdictHTML(rows)
    + `<div class="ctl sov-ctl">${scopeChips()}<span class="sep"></span><span class="sov-lbl">Stress</span>${bchips}<span class="spacer"></span><span class="mut" id="sov-ovcnt"></span></div>`
    + how("One row per government, ranked by carry stress; red = adds to strain. ▾ on any header filters, a click sorts, a row opens the country. The last row totals the rows shown.",
      `<p><b>Read left to right as a story.</b> STOCK is how much is owed; COST is what it costs today (interest % of GDP and in dollars, the revenue base it is paid from — general government income from all sources: taxes, social contributions, grants, dividends, royalties and fees, not just tax — interest as a share of that revenue, the effective rate on the whole stock) and what new debt costs (10Y); the <b>wedge</b> is the gap between the two — positive means the bill will rise as old cheap bonds are refinanced. DYNAMICS asks whether debt / GDP grows on its own: <b>r − g</b> above zero means interest outruns growth, and the <b>fiscal gap</b> is how many points of GDP the budget is away from holding debt / GDP flat. HOLDERS shows how much sits with foreigners (fast money sells first) and with the central bank. CURVE is the market's latest verdict.</p>
       <p><b>Worked example:</b> a country with debt at 120% of GDP, an effective rate of 3.5% and nominal growth of 4.0% has r − g = −0.5 pts; to keep debt at 120% it can run a primary deficit of 0.5 × 120 ÷ 1.04 ≈ 0.6% of GDP. If it actually runs a 3.0% primary deficit, the fiscal gap is 2.4 pts: debt / GDP keeps rising unless the budget tightens by about that much.</p>
       <p><b>Total row:</b> the rows shown, solved as one government. Dollar columns are sums; ratios are sum ÷ sum (all interest ÷ all GDP, not an average of percentages); rates, shares and the score are weighted by each government's debt. A small n/N marks an aggregate only part of the rows feed (interest is not published for Hong Kong, Singapore and Taiwan). The total's Δ columns are in US dollars. Header filters and the stress chips re-total.</p>
       <p>Levels alone mislead: Japan carries over 200% of GDP at well under 1% effective rate, Italy far less at 3%. Δ columns compare the latest actual year with the one before (IMF WEO actuals; forecasts are on the country page).</p>`)
    + '<div id="sov-ovtbl"></div>';
  const box = body.querySelector("#sov-ovtbl");
  regTable("sov-ov", box, ovCols(rows), () => scopeRows().filter(inB), { sort: { k: "score", dir: -1 }, foot: ovFoot,
    after: (shown, all) => { const c = ROOT?.querySelector("#sov-ovcnt"); if (c) c.textContent = `${shown.length} of ${all.length} shown · data year ${mode(all.map(r => r.la)) ?? "—"}`; } });
}
const mode = a => { const m = new Map(); a.filter(fin).forEach(v => m.set(v, (m.get(v) || 0) + 1)); return [...m.entries()].sort((x, y) => y[1] - x[1])[0]?.[0]; };

/* ================================================================ COUNTRY */
function countrySelect(cur) {
  const opt = r => `<option value="${r.iso3}"${r.iso3 === cur ? " selected" : ""}>${esc(r.name)} · ${esc(r.iso3)}</option>`;
  const core = M.order.filter(r => r.core), rest = M.order.filter(r => !r.core);
  return `<select data-sel="c" class="sov-sel" title="Pick a government: the core 22 Cockpit markets first, then every other country.">${core.length ? `<optgroup label="Core 22 markets">${core.map(opt).join("")}</optgroup>` : ""}${rest.length ? `<optgroup label="All other countries">${rest.map(opt).join("")}</optgroup>` : ""}</select>`;
}
function card(id, title, cnt, line, howBody, cls = "") {
  return `<section class="card sov-card ${cls}"><h3>${title}${cnt ? ` <span class="cnt">${cnt}</span>` : ""}</h3>${how(line, howBody)}<div class="sov-box" id="${id}"></div></section>`;
}
function pageCountry(body) {
  const iso = M.by3[curC()] ? curC() : "USA", r = M.by3[iso] || M.order[0];
  if (!r) { body.innerHTML = nb("debt.json", "Country pages"); return; }
  LS.set("sov-c", r.iso3);
  const i = M.order.indexOf(r), prev = M.order[(i - 1 + M.order.length) % M.order.length], next = M.order[(i + 1) % M.order.length];
  const yoyH = r.h?.yoy || {};
  const kp = [
    kpi("Debt", usd(r.debt_usd), "", fin(r.d_pct_usd) ? stress(r.d_pct_usd, 1, "% in $") : "", r.la ? String(r.la) : "", "General government gross debt in US dollars (IMF WEO), latest actual year; the change is in US dollars (FX moves it)." + (r.iso3 === "USA" ? " The IMF figure is federal + state & local debt held outside government; Treasury's $40 tn+ total public debt (US detail below) also counts the trust funds' holdings." : "")),
    kpi("Debt % GDP", fin(r.debt_gdp) ? nf(r.debt_gdp, 1) : "—", "%", stress(r.d_pp, 1, " pp"), "1Y", "Gross debt as a share of GDP and its one-year change in percentage points."),
    kpi("Interest bill", usd(r.int_usd), "", fin(r.int_pct) ? stress(r.int_pct, 1, "%") : "", r.int_y ? String(r.int_y) : "", "Interest paid in the year, US dollars (interest % of GDP × GDP); change in local currency."),
    kpi("Interest % GDP", fin(r.int_gdp) ? nf(r.int_gdp, 2) : "—", "%", stress(r.int_pp, 2, " pp"), r.int_y && r.int_y !== r.la ? String(r.int_y) : "1Y", OV_TIP.int_gdp + ` Basis for ${r.name}: ${basisL(r.c)}.`),
    kpi("Interest % rev", fin(r.int_rev) ? nf(r.int_rev, 1) : "—", "%", "", "strain ≥ 10–15%", OV_TIP.int_rev),
    kpi("Eff. rate", fin(r.eff) ? nf(r.eff, 2) : "—", "%", "", "on the stock", OV_TIP.eff),
    kpi("10Y yield", fin(r.y10) ? nf(r.y10, 2) : "—", "%", fin(r.d10_1y) ? stress(r.d10_1y, 0, " bp") : "", "1Y", OV_TIP.y10),
    kpi("Wedge", fin(r.wedge) ? sg(r.wedge, 0) : "—", "bp", "", "10Y − eff.", OV_TIP.wedge),
    kpi("r − g", fin(r.rmg) ? sg(r.rmg, 2) : "—", "pts", "", fin(r.gap) ? `gap ${sg(r.gap, 1)}` : "", OV_TIP.rmg + " The fiscal gap is shown under it."),
    kpi("Foreign held", fin(r.foreign) ? nf(r.foreign, 1) : "—", "%", fin(yoyH.foreign_pp) ? plain(yoyH.foreign_pp, 1, " pp") : "", "1Y", OV_TIP.foreign),
    kpi("Central bank", fin(r.cb) ? nf(r.cb, 1) : "—", "%", fin(yoyH.cb_pp) ? plain(yoyH.cb_pp, 1, " pp") : "", "1Y", OV_TIP.cb),
  ].join("");
  const isUS = r.iso3 === "USA" && r.c?.us, st = r.c?.structure;
  body.innerHTML = `<div class="ctl sov-ctl">
      <button class="chip sov-step" data-nav="${hashFor({ p: "country", c: prev.iso3 })}" title="Previous: ${esc(prev.name)}">‹</button>${countrySelect(r.iso3)}<button class="chip sov-step" data-nav="${hashFor({ p: "country", c: next.iso3 })}" title="Next: ${esc(next.name)}">›</button>
      <span class="sov-hd"><span class="mk">${esc(r.iso2 || r.iso3)}</span> <b>${esc(r.name)}</b> <span class="mut">${esc(r.region)} · ${esc(r.ccy)}</span> ${bkPill(r.bucket, scoreTip(r))} ${fin(r.score) ? `<span class="mut" title="${esc(scoreTip(r))}">score ${nf(r.score, 0)} · ${r.n_score}/5 inputs</span>` : ""}</span>
      <span class="spacer"></span><button class="chip" data-nav="${hashFor({ p: "owners", c: r.iso3 })}" title="Which countries hold this government's debt">Who owns it ↗</button></div>
    <div class="kpis sov-kpis">${kp}</div>
    <div class="grid g3">
      ${card("sov-c-split", "Who holds it", "$ · domestic vs foreign", "The debt stock split between residents and non-residents, in US dollars.", "<p>Each quarter's foreign share (IMF investor base / Eurostat / TIC) times that year's gross debt in dollars. A rising orange band with a flat blue one means foreigners bought the marginal bond; the reverse means the country is financing itself at home (banks, pensions, the central bank).</p>")}
      ${card("sov-c-debt", "Debt % of GDP", "actual · IMF forecast dashed", "Gross debt over time; the dashed stretch is the IMF WEO forecast.", "<p>The solid line ends at the last actual year; dashed is the IMF projection, which assumes today's policies. A forecast that keeps rising is the IMF saying the primary balance is short of the debt-stabilising one (see the r − g box).</p>")}
      ${card("sov-c-int", "Interest bill", "% of GDP · % of revenue", "Interest paid as a share of the economy (left axis) and of tax revenue (right axis).", "<p>% of revenue is the agencies' yardstick: above 10–15% the bill starts crowding out everything else. It moves with a lag to market yields because only maturing debt is refinanced at today's rates.</p>")}
      ${card("sov-c-eff", "Effective rate vs market yields", "annual eff. rate · weekly 2Y/10Y/30Y", "What the government pays on average (red) against what new debt costs (2Y, 10Y, 30Y).", "<p>When the market lines sit above the red line the average cost will keep rising as old bonds roll; the distance is the wedge. The red line is annual (interest ÷ last year's debt), the yields are weekly closes.</p>")}
      ${card("sov-c-mix", "Holder mix", "six types · % of the stock", "Who holds the debt by type: central bank, domestic banks and non-banks, foreign official, banks and non-banks.", "<p>Blues are residents, warm colours foreigners. Central-bank holdings are price-insensitive (QE) until QT; domestic banks tie the state to its banks; pensions and insurers buy duration; foreign official money follows reserves; foreign non-banks are the fastest to sell.</p>")}
      ${card("sov-c-curve", "Curve today vs a year ago", "benchmark yields · Δ bp", "Today's benchmark curve (solid) against one year ago (dashed); labels are the change in bp.", "<p>Red labels = yields up over the year (new debt dearer), green = down. A curve that rose at the long end while the short end fell is a term-premium story (supply, inflation risk), not a policy story.</p>")}
    </div>
    <div class="${isUS || st ? "grid g2" : ""}">
      <section class="card sov-card" id="sov-c-rg"></section>
      ${isUS ? '<section class="card sov-card" id="sov-c-us"></section>' : st ? '<section class="card sov-card" id="sov-c-eu"></section>' : ""}
    </div>`;
  safe("split", () => drawSplit(r));
  safe("debt", () => drawDebt(r));
  safe("int", () => drawInterest(r));
  safe("eff", () => drawEff(r));
  safe("mix", () => drawMix(r));
  safe("curve", () => drawCurve(r));
  safe("rg", () => drawRG(r));
  if (isUS) safe("us", () => drawUS(r));
  else if (st) safe("eu", () => drawEU(r, st));
}
function holderHist(r) { return (r.h?.history || []).map(x => ({ d: pdate(x.period), p: x.period, pct: x.pct || {}, usd: x.usd_bn || {} })).filter(x => x.d).sort((a, b) => a.d < b.d ? -1 : 1); }
function drawSplit(r) {
  const box = ROOT.querySelector("#sov-c-split"); if (!box) return;
  if (!D.holders) { box.innerHTML = nb("holders.json", "Domestic vs foreign"); return; }
  const hh = holderHist(r);
  const dusd = d => { const y = +d.slice(0, 4); return at(r.c, "debt_usd_bn", y) ?? at(r.c, "debt_usd_bn", y - 1) ?? r.debt_usd; };
  const dom = x => fin(x.pct.domestic) ? x.pct.domestic : SIDE("D").reduce((s, [k]) => s + (x.pct[k] || 0), 0);
  const fo = x => fin(x.pct.foreign) ? x.pct.foreign : SIDE("F").reduce((s, [k]) => s + (x.pct[k] || 0), 0);
  if (hh.length >= 2) {
    const own = hh.every(x => fin(x.usd.domestic) && fin(x.usd.foreign));      // one basis for the whole series, never mixed
    stackArea(box, { x: hh.map(x => x.d), label: i => hh[i].p, height: 190, yFmt: axUsd, vFmt: (v, s) => `${usd(v)} · ${pc(v / s * 100, 0)}`,
      layers: [{ name: "Domestic", color: "var(--blue)", vals: hh.map(x => { if (own) return x.usd.domestic; const t = dusd(x.d); return fin(t) ? dom(x) / 100 * t : null; }) },
        { name: "Foreign", color: "var(--orange)", vals: hh.map(x => { if (own) return x.usd.foreign; const t = dusd(x.d); return fin(t) ? fo(x) / 100 * t : null; }) }] });
    box.insertAdjacentHTML("beforeend", `<p class="note sov-basis">${own ? `$ as reported by ${esc(r.h?.source_label || r.h?.source || "the holder source")}` : "holder shares × IMF gross debt in $ for each year"} · latest ${esc(hh[hh.length - 1].p)}</p>`);
  } else if (fin(r.foreign)) {
    const t = r.debt_usd, f = r.foreign;
    box.innerHTML = `<div class="sov-split" title="${esc(`as of ${r.h?.as_of || "—"} · ${r.h?.source || ""}`)}"><i style="width:${100 - f}%;background:var(--blue)">Domestic ${pc(100 - f, 0)} · ${usd(t * (100 - f) / 100)}</i><i style="width:${f}%;background:var(--orange)">${f >= 12 ? `Foreign ${pc(f, 0)}` : ""}</i></div><p class="note">Foreign ${pc(f)} · ${usd(t * f / 100)}. No history in the source — ${esc(r.h?.source_label || r.h?.source || "source n/a")}${r.h?.as_of ? `, ${esc(r.h.as_of)}` : ""}.</p>`;
  } else box.innerHTML = '<div class="empty">No holder detail from the sources for this country.</div>';
}
const axUsd = v => v >= 1000 ? "$" + nf(v / 1000, v >= 10000 || v % 1000 === 0 ? 0 : 1) + "tn" : "$" + nf(v, 0) + "bn";
function drawDebt(r) {
  const box = ROOT.querySelector("#sov-c-debt"); if (!box) return;
  if (!r.c) { box.innerHTML = nb("debt.json", "Debt path"); return; }
  const la = r.la ?? 9999, ys = years(r.c, "debt_gdp");
  const act = ys.filter(y => y <= la).map(y => [`${y}-12-31`, at(r.c, "debt_gdp", y)]), fc = ys.filter(y => y >= la).map(y => [`${y}-12-31`, at(r.c, "debt_gdp", y)]);
  const net = years(r.c, "net_debt_gdp").filter(y => y <= la).map(y => [`${y}-12-31`, at(r.c, "net_debt_gdp", y)]);
  lineChart(box, { height: 190, series: [{ name: "gross debt % GDP", pts: act, color: PAL.blue, width: 2, fmt: v => pc(v) }, { name: "IMF forecast", pts: fc, color: PAL.blue, dash: "5 4", width: 1.6, fmt: v => pc(v) },
    ...(net.length ? [{ name: "net debt", pts: net, color: PAL.violet, width: 1.1, fmt: v => pc(v) }] : [])] });
}
function drawInterest(r) {
  const box = ROOT.querySelector("#sov-c-int"); if (!box) return;
  if (!r.c) { box.innerHTML = nb("debt.json", "Interest bill"); return; }
  const la = r.la ?? 9999, y0 = la - 20;
  lineChart(box, { height: 190, series: [
    { name: "interest % GDP", pts: years(r.c, "interest_gdp").filter(y => y >= y0 && y <= la).map(y => [`${y}-12-31`, at(r.c, "interest_gdp", y)]), color: PAL.blue, width: 2, fmt: v => pc(v, 2) },
    { name: "forecast", pts: years(r.c, "interest_gdp").filter(y => y >= la).map(y => [`${y}-12-31`, at(r.c, "interest_gdp", y)]), color: PAL.blue, dash: "5 4", width: 1.4, fmt: v => pc(v, 2) },
    { name: "% of revenue (right)", axis: "r", pts: years(r.c, "interest_rev_pct").filter(y => y >= y0 && y <= la).map(y => [`${y}-12-31`, at(r.c, "interest_rev_pct", y)]), color: PAL.orange, width: 1.6, fmt: v => pc(v) },
  ] });
  box.insertAdjacentHTML("beforeend", `<p class="note sov-basis">Interest basis: ${esc(basisL(r.c))}${r.int_y && r.int_y !== r.la ? ` · latest value ${r.int_y}` : ""}${r.c?.basis?.interest_note ? ` · ${esc(r.c.basis.interest_note)}` : ""}</p>`);
}
function drawEff(r) {
  const box = ROOT.querySelector("#sov-c-eff"); if (!box) return;
  const wk = r.m?.hist?.weekly || [];
  const t0 = wk.length ? +String(wk[0][0]).slice(0, 4) : (r.la ?? 2025) - 10;
  const eff = r.c ? yearPts(r.c, "eff_rate", t0, r.la ?? 9999) : [];
  const col = i => wk.map(w => [w[0], w[i]]);
  if (!eff.length && !wk.length) { box.innerHTML = '<div class="empty">no effective rate or market curve for this country</div>'; return; }
  lineChart(box, { height: 190, series: [
    { name: "effective rate", pts: eff, color: PAL.red, width: 2.4, fmt: v => yl(v) },
    ...(wk.length ? [{ name: "2Y", pts: col(1), color: PAL.violet, width: 1.1, fmt: v => yl(v) }, { name: "10Y", pts: col(2), color: PAL.blue, width: 1.4, fmt: v => yl(v) }, { name: "30Y", pts: col(3), color: PAL.amber, width: 1.1, fmt: v => yl(v) }] : []),
  ] });
  if (!wk.length) box.insertAdjacentHTML("beforeend", '<p class="note">No market curve in the Cockpit store for this country — effective rate only.</p>');
}
function drawMix(r) {
  const box = ROOT.querySelector("#sov-c-mix"); if (!box) return;
  if (!D.holders) { box.innerHTML = nb("holders.json", "Holder mix"); return; }
  const hh = holderHist(r), parts = Array.isArray(r.h?.parts) && r.h.parts.length ? r.h.parts.filter(k => PART[k]).sort((a, b) => PORDER.indexOf(a) - PORDER.indexOf(b)) : null;
  const typed = parts ? parts.filter(k => k !== "domestic" && k !== "foreign") : null;
  if (parts && !typed.length) { box.innerHTML = `<div class="empty">No holder detail from the sources${fin(r.foreign) ? ` — domestic ${pc(100 - r.foreign, 0)} · foreign ${pc(r.foreign, 0)} only (${esc(r.h?.source_label || r.h?.source || "")})` : ""}.</div>`; return; }
  if (parts && hh.length >= 2) {
    stackArea(box, { x: hh.map(x => x.d), label: i => hh[i].p, pct: true, height: 190, yFmt: v => v + "%", vFmt: v => pc(v),
      layers: parts.map(k => ({ name: PART[k][1], color: PART[k][2], vals: hh.map(x => x.pct[k]) })) });
    return;
  }
  if (parts && r.h?.pct) {
    const p = r.h.pct;
    box.innerHTML = `<div class="sov-split">${parts.filter(k => fin(p[k])).map(k => `<i style="width:${p[k]}%;background:${PART[k][2]}" title="${esc(`${PART[k][1]} ${pc(p[k])}`)}">${p[k] >= 9 ? pc(p[k], 0) : ""}</i>`).join("")}</div>`;
    legendDiv(box, parts.filter(k => fin(p[k])).map(k => ({ name: PART[k][1], color: PART[k][2] })));
    return;
  }
  const six = HTYPES.filter(([k]) => hh.some(x => fin(x.pct[k])));
  if (hh.length >= 2 && six.length) {
    const resid = (x, side, tot) => { if (!fin(x.pct[tot])) return null; const v = x.pct[tot] - SIDE(side).reduce((s, [k]) => s + (fin(x.pct[k]) ? x.pct[k] : 0), 0); return v > 0.3 ? v : null; };
    const rest = [["D", "domestic", "Domestic, not split", "color-mix(in srgb,var(--blue) 30%,var(--panel2))"], ["F", "foreign", "Foreign, not split", "color-mix(in srgb,var(--orange) 55%,var(--panel))"]]
      .map(([sd, tot, l, c]) => ({ sd, name: l, color: c, vals: hh.map(x => resid(x, sd, tot)) })).filter(L_ => L_.vals.some(fin));
    const layers = [...six.filter(t => t[3] === "D").map(([k, l, c]) => ({ name: l, color: c, vals: hh.map(x => x.pct[k]) })), ...rest.filter(x => x.sd === "D"),
      ...six.filter(t => t[3] === "F").map(([k, l, c]) => ({ name: l, color: c, vals: hh.map(x => x.pct[k]) })), ...rest.filter(x => x.sd === "F")];
    stackArea(box, { x: hh.map(x => x.d), label: i => hh[i].p, pct: true, height: 190, yFmt: v => v + "%", vFmt: v => pc(v), layers });
  } else if (r.h?.pct && HTYPES.some(([k]) => fin(r.h.pct[k]))) {
    const p = r.h.pct;
    box.innerHTML = `<div class="sov-split">${HTYPES.filter(([k]) => fin(p[k])).map(([k, l, c]) => `<i style="width:${p[k]}%;background:${c}" title="${esc(`${l} ${pc(p[k])}`)}">${p[k] >= 9 ? pc(p[k], 0) : ""}</i>`).join("")}</div>`;
    legendDiv(box, HTYPES.filter(([k]) => fin(p[k])).map(([, l, c]) => ({ name: l, color: c })));
  } else box.innerHTML = `<div class="empty">No holder detail from the sources${fin(r.foreign) ? ` — domestic ${pc(100 - r.foreign, 0)} · foreign ${pc(r.foreign, 0)} only` : ""}.</div>`;
}
const TEN = [["01Y", "1Y"], ["02Y", "2Y"], ["03Y", "3Y"], ["05Y", "5Y"], ["10Y", "10Y"], ["20Y", "20Y"], ["30Y", "30Y"]];
function drawCurve(r) {
  const box = ROOT.querySelector("#sov-c-curve"); if (!box) return;
  if (!D.curves) { box.innerHTML = nb("curves.json", "Curve"); return; }
  const t = r.m?.tenors || {};
  curveChart(box, TEN.filter(([k]) => fin(t[k]?.y)).map(([k, l]) => ({ l, name: r.name, now: t[k].y, d: t[k].d1y_bp, ago: fin(t[k].d1y_bp) ? t[k].y - t[k].d1y_bp / 100 : null, suspect: !!t[k].suspect })));
}
function drawRG(r) {
  const box = ROOT.querySelector("#sov-c-rg"); if (!box) return;
  const head = `<h3>r − g: does the debt grow on its own? <span class="cnt">${r.la ? `year ${r.la}` : ""}</span></h3>`;
  if (!r.c) { box.innerHTML = head + nb("debt.json", "Debt dynamics"); return; }
  const dPrev = at(r.c, "debt_gdp", (r.la ?? 0) - 1) ?? r.debt_gdp, g = r.g, eff = r.eff, pb = r.pb;
  let s = '<p class="note">Not enough inputs for the worked numbers.</p>';
  if ([dPrev, g, eff, pb].every(fin)) {
    const stab = fin(r.stab) ? r.stab : (eff - g) / 100 / (1 + g / 100) * dPrev, gap = fin(r.gap) ? r.gap : stab - pb;
    const per1 = dPrev / (1 + g / 100) / 100, wedgeAdd = fin(r.y10) ? (r.y10 - eff) * per1 : null;
    s = `<p class="sov-rgs">To hold debt at <b>${pc(dPrev)}</b> of GDP with an effective rate r of <b>${yl(eff)}</b> and nominal growth g of <b>${yl(g)}</b>, the primary balance can run <b>${sg(stab, 1)}%</b> of GDP${eff < g ? " (growth does part of the work)" : " (interest outruns growth, so it needs a surplus)"}; it runs <b>${sg(pb, 1)}%</b> → ${gap > 0 ? `a gap of <b class="neg">${nf(gap, 1)} pts</b> of GDP: debt / GDP keeps rising unless the budget tightens by about that much.` : `<b class="pos">${nf(-gap, 1)} pts</b> of room: debt / GDP holds or falls at this pace.`}</p>
      <p class="note">Each extra point on r raises the balance needed by about ${nf(per1, 2)} pts of GDP (debt ÷ (1 + g)).${fin(wedgeAdd) ? ` If the whole stock repriced at today's 10Y (${yl(r.y10)}, wedge ${sg(r.wedge, 0)} bp), that alone would move it by ${sg(wedgeAdd, 1)} pts.` : ""}</p>`;
  }
  const la = r.la ?? 2025, yrs = [la - 4, la - 3, la - 2, la - 1, la, la + 1, la + 2];
  const R = [["Debt % GDP", "debt_gdp", 1], ["Interest % GDP", "interest_gdp", 2], ["Eff. rate %", "eff_rate", 2], ["Nominal growth %", "nominal_growth", 1], ["r − g, pts", "r_minus_g", 2],
    ["Primary balance", "primary_balance_gdp", 1], ["Stabilising balance", "debt_stab_pb", 1], ["Fiscal gap", "fiscal_gap", 1]];
  const tbl = `<div class="wrap sov-dyn"><table><thead><tr><th class="l nosort">% of GDP unless noted</th>${yrs.map(y => `<th class="nosort${y > la ? " fc" : ""}" title="${y > la ? "IMF forecast" : "actual"}">${y}${y > la ? "ᶠ" : ""}</th>`).join("")}</tr></thead><tbody>`
    + R.map(([l, k, dp]) => `<tr><td class="l">${l}</td>${yrs.map(y => { const v = at(r.c, k, y); return `<td class="${y > la ? "fc" : ""}">${fin(v) ? (k === "fiscal_gap" || k === "r_minus_g" ? stress(v, dp) : nf(v, dp)) : NA}</td>`; }).join("")}</tr>`).join("") + "</tbody></table></div>";
  box.innerHTML = head + s + tbl + `<details class="sov-how"><summary>How to read</summary><div class="sov-howb"><p>r is the effective rate on the stock (interest ÷ last year's debt), g nominal GDP growth. Debt / GDP is stable when the primary balance (budget before interest) equals (r − g) ÷ (1 + g) × last year's debt. The fiscal gap is that stabilising balance minus the actual one: positive = debt / GDP rises. ᶠ = IMF forecast years.</p></div></details>`;
}
function drawUS(r) {
  const box = ROOT.querySelector("#sov-c-us"); if (!box) return;
  const u = r.c.us, tic = D.holders?.us?.tic, total = toBn(u.total), intra = toBn(u.intragov ?? D.holders?.us?.intragov), pub = toBn(u.held_public);
  const fed = toBn(D.holders?.us?.fed?.soma_usd_bn ?? u.soma?.treasuries_usd_bn), forT = toBn(tic?.foreign_total);
  const parts = [["Fed", "Fed (SOMA)", fed, "var(--violet)", "Treasuries held by the Federal Reserve's System Open Market Account (NY Fed), at par."],
    ["Trust funds", "Government accounts", intra, "color-mix(in srgb,var(--violet) 45%,var(--blue))", "Intragovernmental holdings: Social Security, Medicare and civil-service pension trust funds — debt the government owes itself."],
    ["Foreign", "Foreign", forT, "var(--orange)", "All foreign holders (TIC major foreign holders, official + private, by custodian country)."],
    ["US private", "US private", fin(total) && [fed, intra, forT].every(fin) ? total - fed - intra - forT : null, "var(--blue)", "Everything else: US banks, money funds, pensions, insurers, mutual funds, households, state and local governments (the residual)."]].filter(p => fin(p[2]));
  const split = fin(total) ? `<div class="sov-split">${parts.map(([s, l, v, c, t]) => `<i style="width:${v / total * 100}%;background:${c}" title="${esc(`${l}: ${usd(v)} · ${pc(v / total * 100)} of ${usd(total)} — ${t}`)}">${v / total > 0.07 ? `${s} ${pc(v / total * 100, 0)}` : ""}</i>`).join("")}</div>`
    + `<p class="note">Total public debt <b>${usd(total)}</b> (FiscalData, ${esc(u.as_of || "")}${fin(u.total_d12m_pct) ? `, ${sg(u.total_d12m_pct, 1)}% on the year` : ""}) = held by the public ${usd(pub)} + government accounts ${usd(intra)}. ${parts.map(([, l, v]) => `${l} <b>${usd(v)}</b>`).join(" · ")}.</p>` : "";
  const ms = u.mspd || {}, mtot = Object.values(ms).map(toBn).filter(fin).reduce((a, b) => a + b, 0), bills = toBn(ms.bills ?? ms.Bills);
  const ar = u.avg_rate || {};
  const facts = `<p class="note">${fin(bills) && mtot ? `Bills <b>${pc(bills / mtot * 100)}</b> of marketable debt (MSPD) · ` : ""}${fin(ar.total_marketable) ? `average rate on marketable debt <b>${yl(ar.total_marketable)}</b> (${["bills", "notes", "bonds", "tips", "frn"].filter(k => fin(ar[k])).map(k => `${k === "tips" ? "TIPS" : k === "frn" ? "FRN" : k} ${nf(ar[k], 2)}`).join(" · ")})` : ""}${fin(u.interest_fytd) ? ` · interest on public issues, fiscal year${u.interest_fytd_fy ? " " + esc(u.interest_fytd_fy) : ""} to ${esc(u.interest_fytd_as_of || "date")}: <b>${usd(toBn(u.interest_fytd))}</b>${fin(u.interest_fytd_d_pct) ? ` (${sg(u.interest_fytd_d_pct, 1)}% on the year before)` : ""}` : ""}.</p>`;
  const mon = (u.interest_monthly || []).map(x => Array.isArray(x) ? [x[0], toBn(x[1])] : x && typeof x === "object" ? [x.month || x.date || x.period, toBn(x.usd_bn ?? x.public ?? x.value ?? x.amount)] : [null, toBn(x)]);
  box.innerHTML = `<h3>United States — Treasury detail <span class="cnt">FiscalData · TIC ${esc(tic?.as_of || "")} · SOMA</span></h3>${split}${facts}
    ${mon.length ? '<div class="sov-sub">Monthly interest on public issues, $bn</div><div class="sov-box" id="sov-us-mon"></div>' : ""}
    <div class="sov-sub">Largest foreign holders (TIC) — 12-month change</div><div id="sov-us-tic"></div>`;
  if (mon.length) vbars(box.querySelector("#sov-us-mon"), mon.map(m => String(m[0] ?? "").replace(/^20(\d\d)-(\d\d).*/, "$2/$1")), mon.map(m => m[1]), v => "$" + nf(v, 0), "var(--blue)");
  const tb = box.querySelector("#sov-us-tic");
  if (!tic?.holders?.length) { tb.innerHTML = nb("holders.json", "TIC holders"); return; }
  const list = tic.holders.filter(h => fin(h.usd_bn) && h.iso3 !== "OTH"), oth = tic.holders.find(h => h.iso3 === "OTH"), mx = Math.max(...list.map(h => h.usd_bn));
  const d12 = h => h.d12m_pct ?? (fin(h.y_ago) && h.y_ago ? (h.usd_bn / h.y_ago - 1) * 100 : null);
  const cols = [
    { k: "name", h: "Holder", l: true, g: true, f: h => `<span data-nav="${hashFor({ p: "owners", c: "USA", h: h.iso3 })}"><span class="mk">${esc(h.iso3)}</span> <span class="nm">${esc(h.name)}</span></span>${custodial(h) ? CUS : ""}`, s: h => h.name, tip: "Country of the holder as TIC records it — where the custodian sits, not necessarily who owns the bond." },
    { k: "usd_bn", h: "$ held", f: h => bar(h.usd_bn, mx, usd(h.usd_bn), "var(--orange)"), tip: "Treasury securities held, $bn (TIC, latest month)." },
    { k: "share", h: "% of debt", f: h => cell(fin(total) ? h.usd_bn / total * 100 : null, v => pc(v, 1)), s: h => fin(total) ? h.usd_bn / total * 100 : null, tip: "Share of total US public debt." },
    { k: "d12m_pct", h: "12m Δ", f: h => plain(d12(h), 1, "%"), s: d12, tip: "Change in holdings over 12 months, % (price moves included)." },
    ...(list.some(h => fin(h.official_pct)) ? [{ k: "official_pct", h: "Official %", f: h => cell(h.official_pct, v => pc(v, 0)), tip: "Share held by the country's official sector (central bank, reserve managers) where TIC reports it." }] : []),
  ];
  regTable("sov-tic", tb, cols, () => list, { sort: { k: "usd_bn", dir: -1 }, maxH: 290,
    after: () => { if (oth || fin(tic.foreign_official_total)) tb.insertAdjacentHTML("beforeend", `<p class="note">${oth ? `All other countries: ${usd(oth.usd_bn)}. ` : ""}${fin(tic.foreign_official_total) ? `Foreign official holders together: <b>${usd(tic.foreign_official_total)}</b> of ${usd(forT)}${fin(tic.foreign_official_y_ago) ? ` (${sg((tic.foreign_official_total / tic.foreign_official_y_ago - 1) * 100, 1)}% on the year)` : ""} — TIC gives no per-country official split.` : ""}</p>`); } });
}
const CUS = ' <span class="sov-cus" title="Custodial centre: securities held there for investors elsewhere (Euroclear in Belgium, Clearstream in Luxembourg, funds in Cayman / Ireland / Bermuda), so the country is where the custodian sits, not who owns the bond.">custodial</span>';
const custodial = h => h.custodial === true || (h.custodial == null && CUSTODIAL.has(h.iso3 || h.holder));
function drawEU(r, st) {
  const box = ROOT.querySelector("#sov-c-eu"); if (!box) return;
  const num_ = v => fin(v) ? v : fin(v?.pc_gdp) ? v.pc_gdp : fin(v?.pct_gdp) ? v.pct_gdp : fin(v?.pct) ? v.pct : null;
  const sh = Object.entries(st.maturity_share_pct || {}).map(([k, v]) => [k, num_(v)]).filter(e => fin(e[1]));
  const gd = Object.entries(st.maturity_buckets || {}).map(([k, v]) => [k, num_(v)]).filter(e => fin(e[1]));
  const useSh = sh.length >= gd.length && sh.length >= 2, ent = useSh ? sh : gd;
  const sum = ent.reduce((s, e) => s + e[1], 0);
  const unit = useSh ? "% of debt" : fin(r.debt_gdp) && Math.abs(sum - r.debt_gdp) < r.debt_gdp * 0.25 ? "% of GDP" : "% of GDP (buckets published)";
  const guar = st.guarantees_gdp ?? st.guarantees, yr = k => st[k] ? ` (${esc(st[k])})` : "";
  const facts = [fin(st.apparent_cost) && `apparent cost of debt <b>${yl(st.apparent_cost)}</b>${yr("apparent_cost_year")} — Eurostat's interest ÷ average debt, beside the IMF-based effective rate ${yl(r.eff)}`,
    fin(st.avg_maturity_years) && `average maturity <b>${nf(st.avg_maturity_years, 1)} years</b>`, fin(st.short_term_pct) && `due within a year <b>${pc(st.short_term_pct)}</b> of the debt`,
    fin(st.fx_share_pct) && `foreign-currency share <b>${pc(st.fx_share_pct, st.fx_share_pct < 1 ? 2 : 1)}</b>${yr("fx_share_year")}`, fin(guar) && `state guarantees <b>${pc(guar)}</b> of GDP${yr("guarantees_year")}`].filter(Boolean);
  box.innerHTML = `<h3>${esc(r.name)} — Eurostat detail <span class="cnt">${esc(st.year || st.as_of || "")}</span></h3>
    <p class="note">${facts.join(" · ") || "No Eurostat structure fields for this country."}.</p>
    ${ent.length ? `<div class="sov-sub">Debt by remaining maturity, ${unit}</div><div class="sov-box" id="sov-eu-mat"></div>` : ""}
    <details class="sov-how"><summary>How to read</summary><div class="sov-howb"><p>The short bucket is what must be refinanced within a year — the fastest channel from market yields into the interest bill; a long average maturity buys time (the UK's ~14 years vs ~6 for many others). A high foreign-currency share means the state cannot print what it owes ("original sin"); guarantees are contingent debt that turns real when a bank or a state firm fails.</p></div></details>`;
  if (ent.length) hbars(box.querySelector("#sov-eu-mat"), { rows: ent.map(([k, v]) => ({ label: k, v, color: "var(--violet)", tip: `<b>${esc(k)}</b>` + trow("var(--violet)", "remaining maturity", nf(v, 1) + " " + unit) })), fmt: v => nf(v, 1) + "%", tick: v => String(v), labelW: 60, rowH: 20 });
}

/* ================================================================ WHO OWNS WHOM */
/* Pairs drawn once: the US as issuer only through TIC Treasuries (IMF PIP's US line is every US debt security, corporates
   included), every other pair summed across its instruments (securities + official loans). */
function pairs(edges) {
  const m = new Map();
  for (const e of edges) {
    if (!fin(e.usd_bn) || !e.holder || !e.issuer) continue;
    if (e.issuer === "USA" && e.instrument && e.instrument !== "treasuries") continue;
    const k = e.holder + ">" + e.issuer, x = m.get(k);
    if (x) { x.usd_bn += e.usd_bn; x.parts.push(e); } else m.set(k, { holder: e.holder, issuer: e.issuer, usd_bn: e.usd_bn, parts: [e], source: e.source, period: e.period, instrument: e.instrument });
  }
  return [...m.values()];
}
/* ---------------------------------------------------------------- change horizons (who owns whom)
   bilateral.json rows carry hist[h] = [period, usd_bn, share_pct|null] for h in meta.horizons (12m · 3y · 5y · 10y · 20y, years back);
   the Δ chip reads them as % of the dollars held (dmode "pct") or as the change in the share of the issuer's debt, pp ("share"). */
const HZ_DEF = { "12m": 1, "3y": 3, "5y": 5, "10y": 10, "20y": 20 };
const hzList = () => Object.entries(D.bilateral?.meta?.horizons || HZ_DEF);
const hzThen = (x, k) => (x.hist && Array.isArray(x.hist[k]) && fin(x.hist[k][1]) && x.hist[k][1] > 0 ? x.hist[k] : null);
function hzVal(x, k, shareNow) {
  const t = hzThen(x, k);
  const shareOk = v => fin(v) && v <= 100;                                                  // all-securities ÷ government debt can exceed 100% (Luxembourg, Hong Kong): no share there
  if (S.dmode === "share") { const s1 = shareNow(x); return t && shareOk(t[2]) && shareOk(s1) ? s1 - t[2] : null; }
  if (t) return (x.usd_bn / t[1] - 1) * 100;
  return k === "12m" ? (x.d12m_pct ?? x.t?.d12m_pct ?? null) : null;              // 12m without hist: the pipeline's own figure
}
function hzCell(x, k, yrs, shareNow) {
  const v = hzVal(x, k, shareNow), t = hzThen(x, k);
  if (!fin(v)) return NA;
  const bits = [];
  if (t) {
    const pct = (x.usd_bn / t[1] - 1) * 100, s1 = shareNow(x);
    bits.push(`${t[0]}: ${usd(t[1])} → ${x.period || "now"}: ${usd(x.usd_bn)}`, `${sg(pct, 1)}% (${sg((Math.pow(x.usd_bn / t[1], 1 / yrs) - 1) * 100, 1)}% a year)`);
    if (fin(t[2]) && fin(s1) && t[2] <= 100 && s1 <= 100) bits.push(`share of the issuer's debt ${pc(t[2], 1)} → ${pc(s1, 1)} (${sg(s1 - t[2], 1)} pp)`);
  } else bits.push("12-month change, % of dollars held");
  return `<span title="${esc(bits.join(" · "))}">${sg(v, 1)}${S.dmode === "share" ? " pp" : "%"}</span>`;
}
function hzCols(shareNow) {
  const per = D.bilateral?.meta?.coverage?.horizon_periods || {};
  return hzList().map(([k, yrs]) => ({
    k: "hz_" + k, h: `${k} Δ`, f: x => hzCell(x, k, yrs, shareNow), s: x => hzVal(x, k, shareNow),
    tip: `Change over ${yrs === 1 ? "12 months" : yrs + " years"}${per.tic?.[k] ? ` (TIC: since ${per.tic[k]}` : ""}${per.pip?.[k] ? `${per.tic?.[k] ? "; " : " ("}IMF: since ${per.pip[k]}` : ""}${per.tic?.[k] || per.pip?.[k] ? ")" : ""}: ${S.dmode === "share" ? "the holding's share of the issuer's debt, percentage points — strips out the growth of the debt stock itself." : "% of the dollars held, price moves included."} Hover a cell for then → now, the yearly rate and the share. Blank = not reported that far back.`,
  }));
}
const dmChips = () => [["pct", "$ %", "Change in the dollars held, %."], ["share", "share pp", "Change in the holding's share of the issuer's total debt, percentage points: did the holder keep pace with issuance?"]]
  .map(([v, l, t]) => `<button class="chip${S.dmode === v ? " on" : ""}" data-dm="${v}" title="${esc(t)}">${l}</button>`).join("");

function pageOwners(body) {
  const B = D.bilateral;
  if (!B) { body.innerHTML = nb("bilateral.json", "Who owns whom"); return; }
  const edges = (B.edges || []).filter(e => fin(e.usd_bn) && e.holder && e.issuer), P_ = pairs(edges);
  const hof = B.holders_of || {}, hby = B.holdings_by || {};
  const issuers = [...new Set([...Object.keys(hof), ...P_.map(e => e.issuer)])];
  const holders = [...new Set([...Object.keys(hby), ...P_.map(e => e.holder)])].filter(h => h !== "OTH");
  const tot = (key, v) => P_.filter(e => e[key] === v).reduce((s, e) => s + e.usd_bn, 0);
  const iss = (hp().get("c") || "USA").toUpperCase(), isu = issuers.includes(iss) ? iss : issuers.includes("USA") ? "USA" : issuers[0];
  const pairOf = (h, i) => P_.find(e => e.holder === h && e.issuer === i);
  const holList = (hof[isu] || P_.filter(e => e.issuer === isu).map(e => ({ holder: e.holder, usd_bn: e.usd_bn }))).filter(x => fin(x.usd_bn));
  const hq = (hp().get("h") || "").toUpperCase(), hol = holders.includes(hq) ? hq : (holList.slice().sort((a, b) => b.usd_bn - a.usd_bn).find(x => x.holder !== "OTH")?.holder || holders[0]);
  const optI = issuers.map(i => [i, tot("issuer", i)]).sort((a, b) => b[1] - a[1]).map(([i, v]) => `<option value="${i}"${i === isu ? " selected" : ""}>${esc(nameOf(i))} · ${usd(v)}</option>`).join("");
  const optH = holders.map(h => [h, tot("holder", h)]).sort((a, b) => b[1] - a[1]).map(([h, v]) => `<option value="${h}"${h === hol ? " selected" : ""}>${esc(nameOf(h))} · ${usd(v)}</option>`).join("");
  const r = M.by3[isu];
  // the issuer's whole holder base, so the foreign lines are read against the full stock
  let base = "";
  if (isu === "USA" && r?.c?.us) {
    const u = r.c.us, total = toBn(u.total), forT = toBn(D.holders?.us?.tic?.foreign_total), fed = toBn(D.holders?.us?.fed?.soma_usd_bn ?? u.soma?.treasuries_usd_bn), intra = toBn(u.intragov);
    if ([total, forT].every(fin)) base = `The United States owes <b>${usd(total)}</b>: foreigners hold <b>${usd(forT)}</b> (${pc(forT / total * 100, 0)})${fin(fed) ? `, the Fed ${usd(fed)} (${pc(fed / total * 100, 0)})` : ""}${fin(intra) ? `, government trust funds ${usd(intra)} (${pc(intra / total * 100, 0)})` : ""}${[fed, intra].every(fin) ? `, and US private holders the remaining ${usd(total - forT - fed - intra)} (${pc((total - forT - fed - intra) / total * 100, 0)})` : ""}. The left table splits the foreign part by country.`;
  } else if (r && fin(r.debt_usd)) {
    base = `${esc(r.name)} owes <b>${usd(r.debt_usd)}</b> (gross, ${r.la ?? ""})${fin(r.foreign) ? `; non-residents hold about <b>${pc(r.foreign, 0)}</b> (${usd(r.debt_usd * r.foreign / 100)})` : ""}${fin(r.cb) ? `, the central bank ${pc(r.cb, 0)}` : ""}. The country lines below are portfolio-survey positions in ALL debt securities issued in ${esc(r.name)} (government, banks and companies) plus official loans, so they are an upper bound for government debt.`;
  }
  body.innerHTML = `<div class="ctl sov-ctl"><span class="sov-lbl">Issuer</span><select data-sel="c" class="sov-sel" title="Whose debt">${optI}</select><span class="sep"></span><span class="sov-lbl">Holder</span><select data-sel="h" class="sov-sel" title="Who holds it">${optH}</select><span class="sep"></span><span class="sov-lbl">Δ as</span>${dmChips()}<span class="spacer"></span>${r ? `<button class="chip" data-nav="${hashFor({ p: "country", c: isu })}">${esc(r.name)} country page ↗</button>` : ""}</div>
    ${base ? `<div class="verdict sov-verdict"><h1>${base}</h1></div>` : ""}
    ${how("Who holds a government's debt, by holder country, and what one holder owns across countries; the Δ columns compare with 1, 3, 5, 10 and 20 years back; a row click follows the money.",
      "<p><b>Sources differ by pair.</b> US Treasuries: TIC major foreign holders (monthly). TIC records the custodian's country, so Belgium (Euroclear), Luxembourg (Clearstream), the Cayman Islands, Ireland and Bermuda show up large while they hold for investors elsewhere — part of China's Treasuries are thought to sit in Belgian custody. Every other pair: IMF portfolio investment positions (annual) in <b>all</b> debt securities issued in that country — the survey has no issuer-sector split, so government, bank and company bonds are mixed — and reserve assets are excluded, so central banks' holdings are missing. Official loans to emerging markets: World Bank IDS (China as a lender shows here).</p><p>% of debt = the holding ÷ the issuer's total debt, so the US line for Japan reads \"Japan holds about 3% of all US public debt\".</p><p><b>Change columns.</b> 12m · 3y · 5y · 10y · 20y compare today's holding with the same month (TIC) or year-end (IMF, World Bank) that many years back. 3y is the post-hike regime (who bought as yields went to 5%); 5y the whole cycle from the QE peak through the hikes; 10y the structural shift (reserve managers out, funds and custodial centres in); 20y the pre-crisis baseline. Over long horizons dollar growth mostly mirrors the growth of the debt stock itself (US debt is about 4½× its 2006 size), so switch Δ to <b>share pp</b> to see who kept pace with issuance and who did not; the hover gives then → now, the yearly rate and the share. Blank = not separately reported that far back (TIC listed only the largest holders before 2012; the IMF survey has no 20-year history for every pair).</p>")}
    <div class="grid g2">
      <section class="card sov-card"><h3>Who holds ${esc(nameOf(isu))}'s debt <span class="cnt">by holder country · $</span></h3><div id="sov-ow-hof"></div></section>
      <section class="card sov-card"><h3>What ${esc(nameOf(hol))} holds <span class="cnt">by issuer country · $</span></h3><div id="sov-ow-hby"></div></section>
    </div>
    <section class="card sov-card"><h3>The largest cross-border holdings <span class="cnt">top 12 pairs</span><span class="sov-h3r">${[["all", "All issuers", "The 12 largest holder → issuer pairs."], ["exus", "Excluding US Treasuries", "Treasuries dominate cross-border holdings; drop them to see the rest of the map."]].map(([v, l, t]) => `<button class="chip${S.ribbon === v ? " on" : ""}" data-sr="${v}" title="${esc(t)}">${l}</button>`).join("")}</span></h3>
      ${how("Holders on the left, issuer countries on the right; each ribbon's width is the dollars held. Highlighted: the issuer and holder picked above.", "<p>Bar heights add up the ribbons on each side. Periods differ (TIC monthly, IMF and World Bank annual) and non-US pairs are all debt securities, not only government bonds — hover a ribbon for its source, period and instrument. “All other” lines are left out.</p>")}
      <div class="sov-box" id="sov-ow-rib"></div></section>`;
  const tic = isu === "USA" ? Object.fromEntries((D.holders?.us?.tic?.holders || []).map(h => [h.iso3, h])) : {};
  const debtTot = isu === "USA" && r?.c?.us ? toBn(r.c.us.total) : r?.debt_usd;
  const lineOf = x => { const p = pairOf(x.holder ?? hol, x.issuer ?? isu); return { instr: x.instruments || p?.parts.map(e => e.instrument) || [], src: [...new Set((p?.parts || []).map(e => srcL(e.source)))].join(" + ") || (x.instruments?.includes("treasuries") ? "TIC" : "—"), period: x.period || p?.period || "" }; };
  const oth = holList.find(x => x.holder === "OTH");
  const hrows = holList.filter(x => x.holder !== "OTH").map(x => ({ ...x, L: lineOf(x), t: tic[x.holder] }));
  const mxH = Math.max(...hrows.map(x => x.usd_bn), 1);
  regTable("sov-hof", ROOT.querySelector("#sov-ow-hof"), [
    { k: "holder", h: "Holder", l: true, g: true, f: x => `<span data-nav="${hashFor({ p: "owners", c: isu, h: x.holder })}"><span class="mk">${esc(x.holder)}</span> <span class="nm">${esc(x.name || nameOf(x.holder))}</span></span>${custodial({ holder: x.holder, custodial: x.custodial ?? x.t?.custodial }) ? CUS : ""}`, s: x => x.name || nameOf(x.holder), tip: "Holder country. A click shows what that holder owns (right)." },
    { k: "usd_bn", h: "$ held", f: x => bar(x.usd_bn, mxH, usd(x.usd_bn), "var(--orange)"), tip: "Holding, US dollars." },
    { k: "pdebt", h: "% of debt", f: x => cell(fin(debtTot) ? x.usd_bn / debtTot * 100 : null, v => pc(v, 1)), s: x => fin(debtTot) ? x.usd_bn / debtTot * 100 : null, tip: "Holding ÷ the issuer's total debt (for non-US issuers an upper bound: the holding includes non-government bonds)." },
    ...hzCols(x => x.share_pct ?? (fin(debtTot) ? x.usd_bn / debtTot * 100 : null)),
    { k: "src", h: "Source", l: true, f: x => `<span class="mut" title="${esc(x.L.instr.map(instrL).join(" + "))}">${esc(x.L.src)} · ${esc(x.L.period)}</span>`, s: x => x.L.src, fv: x => x.L.src, tip: "Source and period of the line; hover for the instrument." },
  ], () => hrows, { sort: { k: "usd_bn", dir: -1 }, maxH: 420,
    after: () => { if (oth) ROOT.querySelector("#sov-ow-hof").insertAdjacentHTML("beforeend", `<p class="note">${esc(oth.name || "All other")}: ${usd(oth.usd_bn)} (not listed).</p>`); } });
  const brows = (hby[hol] || P_.filter(e => e.holder === hol).map(e => ({ issuer: e.issuer, usd_bn: e.usd_bn }))).filter(x => fin(x.usd_bn)).map(x => ({ ...x, L: lineOf({ ...x, holder: hol }) }));
  const mxB = Math.max(...brows.map(x => x.usd_bn), 1);
  regTable("sov-hby", ROOT.querySelector("#sov-ow-hby"), [
    { k: "issuer", h: "Issuer", l: true, g: true, f: x => `<span data-nav="${hashFor({ p: "owners", c: x.issuer, h: hol })}"><span class="mk">${esc(x.issuer)}</span> <span class="nm">${esc(x.name || nameOf(x.issuer))}</span></span>`, s: x => x.name || nameOf(x.issuer), tip: "Country whose debt is held. A click makes it the issuer (left)." },
    { k: "usd_bn", h: "$ held", f: x => bar(x.usd_bn, mxB, usd(x.usd_bn), "var(--blue)"), tip: "Holding, US dollars." },
    ...hzCols(x => x.share_pct ?? null),
    { k: "instr", h: "Instrument", l: true, f: x => `<span class="mut">${esc(x.L.instr.map(instrL).join(" + ") || "—")}</span>`, s: x => x.L.instr.join(" "), fv: x => x.L.instr.map(instrL).join(" + ") || null, tip: "US Treasuries (TIC), all debt securities issued in the country (IMF PIP) or official bilateral loans (World Bank IDS)." },
    { k: "per", h: "Period", l: true, f: x => `<span class="mut">${esc(x.L.period || "—")}</span>`, s: x => x.L.period || null, tip: "Reference period of the line." },
  ], () => brows, { sort: { k: "usd_bn", dir: -1 }, maxH: 420 });
  const top = P_.filter(e => e.holder !== "OTH" && e.issuer !== "OTH" && (S.ribbon !== "exus" || e.issuer !== "USA")).sort((a, b) => b.usd_bn - a.usd_bn).slice(0, 12).map(e => ({ ...e }));
  safe("ribbon", () => ribbon(ROOT.querySelector("#sov-ow-rib"), top, { c: isu, h: hol }));
  const cov = B.meta?.coverage;
  if (cov) ROOT.querySelector("#sov-ow-rib").insertAdjacentHTML("beforeend", `<p class="note">${nf(cov.n_pairs || edges.length)} holder → issuer lines · ${esc(cov.period || "")}</p>`);
}

/* ================================================================ YIELDS VS DEBT */
function pageYields(body) {
  if (!D.curves) { body.innerHTML = nb("curves.json", "Yields vs debt"); return; }
  const cs = D.curves.corr?.cross_section || {}, rows = M.rows.filter(r => r.m);
  const line = `Across ${cs.n || rows.length} markets the level of debt barely explains yields: Spearman ρ(debt / GDP, 10Y) ${fin(cs.spearman_debt_vs_10y) ? sg(cs.spearman_debt_vs_10y, 2) : "—"}, ρ(debt / GDP, real 10Y) ${fin(cs.spearman_debt_vs_real10y) ? sg(cs.spearman_debt_vs_real10y, 2) : "—"}${fin(cs.spearman_foreign_vs_10y) ? `, ρ(foreign share, 10Y) ${sg(cs.spearman_foreign_vs_10y, 2)}` : ""}. Inflation, the central bank's share and whether a country borrows in a currency it prints do the explaining.`;
  body.innerHTML = `<div class="verdict sov-verdict"><div class="vrow"><span class="mut sov-asof">${esc(cs.latest_year ? `debt year ${cs.latest_year}` : "")}${D.curves.meta?.as_of ? ` · yields ${esc(D.curves.meta.as_of)}` : ""}</span></div><h1>${line}</h1></div>
    <div class="grid g2">
      <section class="card sov-card"><h3>Debt / GDP vs the 10-year yield <span class="cnt">bubble = debt in $</span><span class="sov-h3r">${[["0", "Nominal 10Y", "10-year benchmark yield."], ["1", "Real 10Y", "10Y minus the latest IMF inflation rate."]].map(([v, l, t]) => `<button class="chip${(S.real ? "1" : "0") === v ? " on" : ""}" data-sx="${v}" title="${esc(t)}">${l}</button>`).join("")}</span></h3>
        ${how("Each bubble is a government: right = more debt, up = higher yield; colour = region.", "<p>If debt drove yields the bubbles would climb from left to right. They don't: Japan sits far right at a low yield, Poland or India mid-left at high ones. What separates them is inflation (switch to <b>real</b> yields and much of the spread closes), who holds the debt (a central bank or captive domestic savers keep yields low) and currency sovereignty (a country that prints its own currency cannot be forced into default on it). ρ is Spearman's rank correlation: −1 to +1, 0 = no relation.</p>")}
        <div class="sov-box" id="sov-y-sc"></div></section>
      <section class="card sov-card"><h3>Does more debt move yields? <span class="cnt">r of annual Δ debt/GDP vs Δ yield</span></h3>
        ${how("Per country and tenor: the correlation between the yearly change in debt / GDP and the yearly change in the yield; n years on hover.", "<p>Positive (red) = in years when debt / GDP rose more, yields tended to rise more. The small number is n, the years of overlap: the yield store starts in 2016, so most markets have 5–9 annual changes, and below 8 the cell is muted — read it as noise. With so few points, even a large |r| is weak evidence; year-to-year, deficits are swamped by policy rates and inflation.</p>")}
        <div id="sov-y-corr"></div></section>
    </div>
    <section class="card sov-card"><h3>Government curves <span class="cnt">benchmark yields · bp changes</span></h3>
      ${how("Every Cockpit government curve: level by tenor, the 10Y's moves over 1W / 1M / 3M / 1Y, slopes and the real 10Y.", "<p>2s10s = 10Y − 2Y in bp (negative = inverted, the market expects cuts); 5s30s the long end's slope (a rising 5s30s with a flat 2s10s is term premium: supply and inflation risk). Real 10Y = 10Y − the latest IMF inflation. ⚠ = flagged by the yield guard as a possible bad print. Red = yields up.</p>")}
      <div id="sov-y-cv"></div></section>`;
  safe("scatter", () => drawScatter());
  safe("corr", () => drawCorr());
  safe("curves", () => drawCurvesTable());
}
function drawScatter() {
  const box = ROOT.querySelector("#sov-y-sc"); if (!box) return;
  const cs = D.curves.corr?.cross_section;
  const src = cs?.points?.length ? cs.points.map(p => ({ r: M.by3[p.iso3], debt: p.debt_gdp, y: S.real ? p.real_10y : p.y10 })) : M.rows.filter(r => r.m).map(r => ({ r, debt: r.debt_gdp, y: S.real ? r.real10 : r.y10 }));
  const pts = src.filter(p => p.r && fin(p.debt) && fin(p.y));
  const mxU = Math.max(...pts.map(p => p.r.debt_usd).filter(fin), 1);
  labelScatter(box, { height: 300, xFmt: v => nf(v, 0) + "%", yFmt: v => nf(v, 1) + "%", xLabel: "debt % of GDP →", yLabel: S.real ? "real 10Y (10Y − inflation)" : "10Y yield",
    points: pts.map(p => ({ x: p.debt, y: p.y, r: fin(p.r.debt_usd) ? 4 + 13 * Math.sqrt(p.r.debt_usd / mxU) : 4, color: M.regCol[p.r.region] || "var(--blue)", label: p.r.iso2 || p.r.iso3, nav: hashFor({ p: "country", c: p.r.iso3 }),
      tip: `<b>${esc(p.r.name)}</b>` + trow("", "debt / GDP", pc(p.debt)) + trow("", "10Y", yl(p.r.y10)) + trow("", "real 10Y", yl(p.r.real10)) + trow("", "inflation", yl(p.r.infl)) + trow("", "debt", usd(p.r.debt_usd)) + trow("", "foreign / CB", `${pc(p.r.foreign, 0)} / ${pc(p.r.cb, 0)}`) })),
    legend: M.regions.filter(g => pts.some(p => p.r.region === g)).map(g => ({ name: g, color: M.regCol[g] })) });
}
function drawCorr() {
  const box = ROOT.querySelector("#sov-y-corr"); if (!box) return;
  const bc = D.curves.corr?.by_country || {};
  const tens = ["02Y", "05Y", "10Y", "30Y"].filter(t => Object.values(bc).some(x => x?.[t]));
  if (!tens.length) { box.innerHTML = '<div class="empty">no correlations in curves.json</div>'; return; }
  const rows = Object.entries(bc).map(([i2, v]) => ({ i2, r: M.by3[I2_3[i2]] || M.rows.find(x => x.iso2 === i2), v }));
  const rc = (x, t) => { const c = x.v?.[t]; if (!c || !fin(c.r)) return NA; const a = Math.min(1, Math.abs(c.r)), col = c.r > 0 ? "var(--red)" : "var(--blue)";
    return `<span class="sov-r${(c.n ?? 99) < 8 ? " thin" : ""}" style="background:color-mix(in srgb,${col} ${Math.round(a * 30)}%,transparent)" title="${esc(`r = ${sg(c.r, 2)} over n = ${c.n ?? "?"} years${c.years ? ` (${c.years.join("–")})` : ""}${(c.n ?? 99) < 8 ? " — fewer than 8 years: read as noise" : ""}`)}">${sg(c.r, 2)}<small>${c.n ?? "?"}</small></span>`; };
  regTable("sov-corr", box, [
    { k: "name", h: "Market", l: true, g: true, f: x => x.r ? nmCell(x.r) : `<span class="mk">${esc(x.i2)}</span>`, s: x => x.r?.name || x.i2, tip: "Government bond market (Cockpit store)." },
    ...tens.map(t => ({ k: "c" + t, h: t.replace(/^0/, ""), f: x => rc(x, t), s: x => x.v?.[t]?.r ?? null, tip: `Correlation of the annual change in debt / GDP with the annual change in the ${t.replace(/^0/, "")} yield (year average); n in the cell hover.` })),
    { k: "n", h: "n", f: x => cell(Math.max(...tens.map(t => x.v?.[t]?.n).filter(fin)), v => nf(v, 0)), s: x => Math.max(-1, ...tens.map(t => x.v?.[t]?.n).filter(fin)), tip: "Years of overlap (longest tenor)." },
  ], () => rows, { sort: { k: "name", dir: 1 }, maxH: 352 });
}
function drawCurvesTable() {
  const box = ROOT.querySelector("#sov-y-cv"); if (!box) return;
  const rows = M.rows.filter(r => r.m);
  const t = (r, k) => { const x = r.m?.tenors?.[k]; return x && fin(x.y) ? `${nf(x.y, 2)}${x.suspect ? '<span class="sov-sus" title="Flagged by the yield guard as a possible bad print.">⚠</span>' : ""}` : NA; };
  regTable("sov-cv", box, [
    { k: "name", h: "Market", l: true, g: true, f: nmCell, s: r => r.name, tip: "Government bond market. A row opens the country page." },
    { k: "y02", h: "2Y", gate: "rate", gateLabel: "Level %", gateTip: "Benchmark government yields, %.", f: r => t(r, "02Y"), tip: "2-year benchmark yield, %." },
    { k: "y05", h: "5Y", f: r => t(r, "05Y"), tip: "5-year benchmark yield, %." },
    { k: "y10", h: "10Y", f: r => t(r, "10Y"), tip: "10-year benchmark yield, %." },
    { k: "y30", h: "30Y", f: r => t(r, "30Y"), tip: "30-year benchmark yield, % (— where there is no 30-year benchmark)." },
    { k: "d10_1w", h: "1W", gate: "spr", gateLabel: "Δ10Y bp", gateTip: "Change in the 10Y over the window, bp. Red = up.", f: r => stress(r.d10_1w, 0), tip: "10Y change over 1 week, bp." },
    { k: "d10_1m", h: "1M", f: r => stress(r.d10_1m, 0), tip: "10Y change over 1 month, bp." },
    { k: "d10_3m", h: "3M", f: r => stress(r.d10_3m, 0), tip: "10Y change over 3 months, bp." },
    { k: "d10_1y", h: "1Y", f: r => stress(r.d10_1y, 0), tip: "10Y change over 1 year, bp." },
    { k: "d02_1y", h: "2Y 1Y", f: r => stress(r.d02_1y, 0), tip: "2Y change over 1 year, bp." },
    { k: "d30_1y", h: "30Y 1Y", f: r => stress(r.d30_1y, 0), tip: "30Y change over 1 year, bp." },
    { k: "s2s10", h: "2s10s", gate: "val", gateLabel: "Shape bp", gateTip: "Curve slopes, bp.", f: r => cell(r.s2s10, v => sg(v, 0)), tip: OV_TIP.s2s10 },
    { k: "s2s10_d1y", h: "Δ 1Y", f: r => plain(r.s2s10_d1y, 0), tip: "Change in 2s10s over one year, bp (positive = steeper)." },
    { k: "s5s30", h: "5s30s", f: r => cell(r.s5s30, v => sg(v, 0)), tip: "30Y minus 5Y, bp: the long end's slope." },
    { k: "real10", h: "Real 10Y", gate: "eq", gateLabel: "Real", gateTip: "10Y minus inflation.", f: r => cell(r.real10, yl), tip: "10Y minus the latest IMF inflation rate, %." },
  ], () => rows, { sort: { k: "y10", dir: -1 } });
}

/* ================================================================ INTEREST BURDEN */
function pageInterest(body) {
  if (!M.rows.length) { body.innerHTML = nb("debt.json", "Interest burden"); return; }
  const rows = scopeRows();
  const hi = rows.filter(r => fin(r.int_rev) && r.int_rev >= 15).sort((a, b) => b.int_rev - a.int_rev);
  const rep = rows.filter(r => fin(r.int_rep) && fin(r.int_now)).sort((a, b) => (b.int_rep - b.int_now) - (a.int_rep - a.int_now));
  const lead = `${hi.length ? `${hi.length} of ${rows.length} governments in ${esc(scopeName())} spend 15% or more of revenue on interest (${hi.slice(0, 4).map(r => `${esc(r.name)} ${pc(r.int_rev, 0)}`).join(", ")}).` : `None of ${rows.length} governments in ${esc(scopeName())} spends 15% or more of revenue on interest.`}`
    + (rep.length ? ` Repriced at today's 10Y, the biggest jump in the bill would be ${rep.slice(0, 3).map(r => `${esc(r.name)} (${nf(r.int_now, 1)} → ${nf(r.int_rep, 1)}% of GDP)`).join(", ")}.` : "");
  body.innerHTML = `<div class="verdict sov-verdict"><div class="vrow"><span class="mut sov-asof">${esc(D.debt?.meta?.as_of ? `debt ${D.debt.meta.as_of}` : "")}</span></div><h1>${lead}</h1></div>
    <div class="ctl sov-ctl">${scopeChips()}<span class="spacer"></span><span class="mut">${rows.length > 25 ? "each chart: the 25 highest of " + rows.length : rows.length + " governments"} · click a row for the country</span></div>
    <div class="grid g2">
      ${card("sov-i-rev", "Interest ÷ revenue", "% · colour = stress bucket", "How much of each tax dollar goes to creditors; the agencies' strain zone starts at 10–15%.", "<p>Bars are coloured by the carry-stress bucket (green Comfortable, amber Watch, red Strained). Above 15% the bill crowds out other spending and leaves little room for a shock; emerging markets with high policy rates sit here even at moderate debt.</p>")}
      ${card("sov-i-eff", "Effective rate vs 10Y", "% · wedge in bp", "What the stock costs on average (violet) against what new 10-year debt costs (blue).", "<p>The red/green bar between the dots is the wedge: red = new debt is dearer than the average old debt, so the bill will keep rising as bonds roll over (faster where maturities are short). Sorted by the wedge.</p>")}
      ${card("sov-i-rep", "Interest bill now vs repriced", "% of GDP", "Today's interest bill (blue) against the bill if the whole stock carried today's 10Y (red).", "<p>Repriced = debt / GDP × 10Y. It is the long-run destination if yields stay where they are, reached over the average maturity of the debt (≈ 3 years for bill-heavy issuers, 7–8 for the UK). Sorted by the jump.</p>")}
      ${card("sov-i-yoy", "Change in the interest bill", "pts of GDP, latest year vs the one before", "One-year change in interest paid as a share of GDP; red = the bill grew faster than the economy.", "<p>This is the flow version of the wedge: where it is red the repricing is already showing up in the budget.</p>")}
    </div>`;
  const top = (k, f = r => r[k]) => rows.filter(r => fin(f(r))).sort((a, b) => f(b) - f(a)).slice(0, 25);
  const nav = r => hashFor({ p: "country", c: r.iso3 });
  const lab = r => r.name.length > 16 ? (r.iso2 || r.iso3) + " " + r.name.slice(0, 12) + "…" : r.name;
  safe("rev", () => hbars(ROOT.querySelector("#sov-i-rev"), { rows: top("int_rev").map(r => ({ label: lab(r), v: r.int_rev, color: BK[r.bucket]?.[2] || "var(--blue)", nav: nav(r), tip: `<b>${esc(r.name)}</b>` + trow("", "interest ÷ revenue", pc(r.int_rev)) + trow("", "interest % GDP", pc(r.int_gdp, 2)) + trow("", "year", r.int_y ?? "—") + trow(BK[r.bucket]?.[2], "stress", r.bucket || "—") })),
    fmt: v => pc(v), tick: v => v + "%", refs: [{ v: 10, label: "10%" }, { v: 15, label: "15%" }], legend: BUCKETS.map(([b, , c]) => ({ name: b, color: c })) }));
  safe("eff", () => dumbbells(ROOT.querySelector("#sov-i-eff"), { rows: rows.filter(r => fin(r.eff) && fin(r.y10)).sort((a, b) => (b.y10 - b.eff) - (a.y10 - a.eff)).slice(0, 25).map(r => ({ label: lab(r), a: r.eff, b: r.y10, nav: nav(r), tip: `<b>${esc(r.name)}</b>` + trow("var(--violet)", "effective rate", yl(r.eff)) + trow("var(--blue)", "10Y", yl(r.y10)) + trow("", "wedge", sg((r.y10 - r.eff) * 100, 0) + " bp") })),
    aName: "effective rate on the stock", bName: "10Y today", aColor: "var(--violet)", bColor: "var(--blue)", tick: v => v + "%", dfmt: d => sg(d * 100, 0) + " bp" }));
  safe("rep", () => dumbbells(ROOT.querySelector("#sov-i-rep"), { rows: rep.slice(0, 25).map(r => ({ label: lab(r), a: r.int_now, b: r.int_rep, nav: nav(r), tip: `<b>${esc(r.name)}</b>` + trow("var(--blue)", "interest now", pc(r.int_now, 2) + " of GDP") + trow("var(--red)", "repriced at 10Y", pc(r.int_rep, 2) + " of GDP") + trow("", "debt / GDP × 10Y", `${pc(r.debt_gdp)} × ${yl(r.y10)}`) })),
    aName: "interest now, % GDP", bName: "repriced at today's 10Y", aColor: "var(--blue)", bColor: "var(--red)", tick: v => v + "%", dfmt: d => sg(d, 1) + " pts" }));
  safe("yoy", () => hbars(ROOT.querySelector("#sov-i-yoy"), { signed: true, rows: top("int_pp", r => r.int_pp).map(r => ({ label: lab(r), v: r.int_pp, color: r.int_pp > 0 ? "var(--red)" : "var(--green)", op: 0.6, nav: nav(r), tip: `<b>${esc(r.name)}</b>` + trow("", "Δ interest % GDP", sg(r.int_pp, 2) + " pts") + trow("", "now", pc(r.int_gdp, 2) + " of GDP") })),
    fmt: v => sg(v, 2), tick: v => sg(v, 1) }));
}

/* ================================================================ shell, sources, events */
function sourcesHTML() {
  const files = [["debt.json", D.debt], ["curves.json", D.curves], ["holders.json", D.holders], ["bilateral.json", D.bilateral]];
  const li = files.map(([f, j]) => j ? `<li><b>${f}</b> <span class="dim">generated ${esc(j.meta?.generated || "—")} · as of ${esc(j.meta?.as_of || "—")}</span><ul>${(j.meta?.sources || []).map(s => `<li>${s.url && !/example\.invalid/.test(s.url) ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>` : esc(s.name)}${s.licence ? ` <span class="dim">· ${esc(s.licence)}</span>` : ""}${s.retrieved ? ` <span class="dim">· retrieved ${esc(s.retrieved)}</span>` : ""}</li>`).join("")}${(j.meta?.notes || []).map(n => `<li class="mut">${esc(n)}</li>`).join("")}</ul></li>` : `<li><b>${f}</b> <span class="neg">not built yet</span></li>`).join("");
  return `<details class="sov-src"><summary>+ Sources and notes</summary><ul>${li}</ul><p class="note">Yields: TradingView government benchmarks from the Cockpit store (yield-guard clean). Statistics: IMF, World Bank, Eurostat, BIS, US Treasury, NY Fed — free sources with attribution. No fair-value or consensus figures.</p></details>`;
}
function shell(page) {
  return `<div class="sov" id="sov-root"><div class="ctl isec sov-pages">${PAGES.map(([id, l, t]) => `<button class="chip${id === page ? " on" : ""}" data-sp="${id}" title="${esc(t)}">${l}</button>`).join("")}<span class="spacer"></span>${fixtureMode() ? '<span class="pill stressed" title="Synthetic numbers from pipeline/sovereign/fixture.py">fixture</span>' : ""}<span class="mut sov-miss"></span></div><div class="sov-body"><div class="loading">Loading sovereign data…</div></div></div>`;
}
const PAGE_FN = { overview: pageOverview, country: pageCountry, owners: pageOwners, yields: pageYields, interest: pageInterest };
function draw() {
  if (!ROOT || !ROOT.isConnected || !M) return;
  const page = curPage(), body = ROOT.querySelector(".sov-body");
  LS.set("sov-page", page);
  ROOT.querySelectorAll("[data-sp]").forEach(b => b.classList.toggle("on", b.dataset.sp === page));
  const miss = ROOT.querySelector(".sov-miss");
  if (miss) { miss.textContent = M.missing.length ? `not built yet: ${M.missing.map(m => m + ".json").join(", ")}` : ""; miss.title = M.missing.length ? `Reading ${base()} — missing files leave their cards empty.` : ""; }
  const key = page + "/" + (page === "country" || page === "owners" ? curC() : "");
  if (S.lastPage !== null && key !== S.lastPage) window.scrollTo(0, 0);
  S.lastPage = key;
  try { PAGE_FN[page](body); body.insertAdjacentHTML("beforeend", sourcesHTML()); }
  catch (e) { console.error("Sovereign · " + page, e); body.innerHTML = `<div class="empty pad">This page failed to draw (${esc(e.message)}). The other pages still work.</div>`; }
}
function onClick(e) {
  const t = e.target;
  if (t.closest("a[href]") || t.closest("select") || t.closest("summary") || t.closest("details.sov-how .sov-howb")) return;
  const sp = t.closest("[data-sp]"); if (sp) { LS.set("sov-page", sp.dataset.sp); const p = sp.dataset.sp; go(hashFor({ p, c: p === "country" || p === "owners" ? hp().get("c") || undefined : undefined, h: p === "owners" ? hp().get("h") || undefined : undefined })); return; }
  const ss = t.closest("[data-ss]"); if (ss) { S.scope = ss.dataset.ss; LS.set("sov-scope", S.scope); draw(); return; }
  const sb = t.closest("[data-sb]"); if (sb) { S.bucket = sb.dataset.sb; draw(); return; }
  const sx = t.closest("[data-sx]"); if (sx) { S.real = sx.dataset.sx === "1"; LS.set("sov-real", S.real ? "1" : "0"); draw(); return; }
  const sr = t.closest("[data-sr]"); if (sr) { S.ribbon = sr.dataset.sr; LS.set("sov-ribbon", S.ribbon); draw(); return; }
  const dm = t.closest("[data-dm]"); if (dm) { S.dmode = dm.dataset.dm; LS.set("sov-dmode", S.dmode); draw(); return; }
  if (t.closest("th")) return;                                                         // sort + ▾ belong to app.js's table kit
  const nv = t.closest("[data-nav]"); if (nv) { go(nv.dataset.nav); return; }
  const tr = t.closest("tbody tr"); if (tr) { const n = tr.querySelector("[data-nav]"); if (n) go(n.dataset.nav); }
}
function onChange(e) {
  const s = e.target.closest("select[data-sel]"); if (!s) return;
  const p = curPage(), q = hp(), o = { p, c: q.get("c") || undefined, h: q.get("h") || undefined };
  o[s.dataset.sel] = s.value;
  if (s.dataset.sel === "c" && p === "owners") o.h = q.get("h") || undefined;
  go(hashFor(o));
}
function mount(main, route, helpers) {
  try {
    if (!live()) return false;
    if (helpers) H = helpers;
    const page = curPage();
    main.innerHTML = shell(page);
    ROOT = main.querySelector("#sov-root");
    ROOT.addEventListener("click", onClick);
    ROOT.addEventListener("change", onChange);
    if (M && LOADBASE === base()) draw();
    else load().then(() => draw()).catch(e => { console.error("Sovereign · load", e); if (ROOT?.isConnected) ROOT.querySelector(".sov-body").innerHTML = '<div class="empty pad">Sovereign data failed to load.</div>'; });
    void route;
    return true;
  } catch (e) { console.error("Sovereign · mount", e); return false; }
}
window.Sovereign = { live, mount, PUBLIC_ON };
