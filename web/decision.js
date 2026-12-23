/* decision.js — "Decide" tab: read a bond as a choice (2026-12-09, branch bonds-decision; BUILD-DEC2 2026-12-15 added the
   rate-path card (web/fedpath.js + data/fed_path.json) and the rating × maturity cushion grid).
   Government vs corporate × short (<3y) / intermediate (3–10y) / long (>10y); for each bond its country, years left, coupon,
   YTM / YTW, Macaulay + modified duration, convexity, DV01, the data's g-spread, and the yield of the SAME-CURRENCY
   government curve at the bond's own maturity ON THE DAY OF ITS PRICE (bonds.json gy, pipeline/day_curves.py; linear between
   TVC tenors) with the spread in bp. An old price is tagged and never compared with today's curve. A plain-English read per
   bond and per bucket. Lock-in stated from the data only (no call/put schedule is in bonds.json).
   Descriptive only — no orders, no recommendations.
   ONE global: window.BondDecision = { mount(main, route, {ensureBonds, curve, spLabel}) } → true when mounted.
   app.js hooks it with three lines (TABS entry, RENDER entry, renderDecide). Delete those + the script tag to undo.
   Data: web/data/bonds.json (TradingView bond screener + IBKR marks, already on the page) and curve.json (TVC government
   yields). Nothing is recomputed that the pipeline already ships; the only arithmetic here is yield − government yield. */
(function () {
  "use strict";
  if (window.BondDecision) return;
  const fin = v => typeof v === "number" && isFinite(v);
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const NA = '<span class="na">—</span>';
  const n = (v, d = 2) => (fin(v) ? v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) : NA);
  const pct = (v, d = 2) => (fin(v) ? n(v, d) + "%" : NA);
  const sbp = v => { if (!fin(v)) return NA; const k = Math.round(v); return (k > 0 ? "+" : k < 0 ? "−" : "") + Math.abs(k).toLocaleString("en-US"); };
  const cpn = v => (fin(v) ? String(+v.toFixed(3)) + "%" : "");
  const bigM = v => (!fin(v) ? NA : v >= 1e9 ? "$" + (v / 1e9).toFixed(v >= 1e10 ? 0 : 1) + "B" : "$" + Math.round(v / 1e6) + "M");
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const dLong = s => { if (!s) return "—"; const [y, m, d] = String(s).split("-").map(Number); return `${d} ${MON[m - 1]} ${y}`; };
  const median = a => { const v = a.filter(fin).sort((x, y) => x - y); if (!v.length) return null; const m = v.length >> 1; return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2; };

  /* ── government curves by currency (same map as app.js CCY_GOV / pipeline CURVE_CCY) ── */
  const CCY_GOV = { USD: ["US", "US Treasury"], EUR: ["DE", "German Bund"], GBP: ["GB", "UK gilt"], CHF: ["CH", "Swiss government"],
    SEK: ["SE", "Swedish government"], NOK: ["NO", "Norwegian government"], DKK: ["DK", "Danish government"],
    AUD: ["AU", "Australian government"], CAD: ["CA", "Canadian government"] };
  const TEN = [["01MY", "1M", 1 / 12], ["03MY", "3M", 0.25], ["06MY", "6M", 0.5], ["01Y", "1Y", 1], ["02Y", "2Y", 2], ["03Y", "3Y", 3],
    ["05Y", "5Y", 5], ["07Y", "7Y", 7], ["10Y", "10Y", 10], ["20Y", "20Y", 20], ["30Y", "30Y", 30]];
  let CURVES = {};   // ccy -> [[years, yield, label, sym]]
  function buildCurves(curve) {
    CURVES = {};
    const tsy = (curve && curve.treasury) || {}, cv = (curve && curve.curves) || {};
    for (const [ccy, [pfx]] of Object.entries(CCY_GOV)) {
      const pts = TEN.map(([s, l, y]) => {
        const k = pfx + s, v = pfx === "US" ? (tsy[k] && tsy[k].y) ?? cv[k] : cv[k];
        return fin(v) ? [y, v, l, k] : null;
      }).filter(Boolean);
      if (pts.length >= 2) CURVES[ccy] = pts;
    }
  }
  /* government yield at the bond's own years: linear between tenors, flat beyond the ends; plus the nearest quoted tenor */
  function govAt(ccy, yrs) {
    const p = CURVES[ccy];
    if (!p || !fin(yrs)) return null;
    let near = p[0];
    for (const q of p) if (Math.abs(q[0] - yrs) < Math.abs(near[0] - yrs)) near = q;
    let y, how;
    if (yrs <= p[0][0]) { y = p[0][1]; how = `${p[0][2]} (shortest quoted)`; }
    else if (yrs >= p[p.length - 1][0]) { y = p[p.length - 1][1]; how = `${p[p.length - 1][2]} (longest quoted)`; }
    else {
      let i = 1; while (p[i][0] < yrs) i++;
      const a = p[i - 1], b = p[i], w = (yrs - a[0]) / (b[0] - a[0]);
      y = a[1] + w * (b[1] - a[1]); how = `${a[2]}–${b[2]}, linear`;
    }
    return { y, how, near: near[2], nearSym: near[3], nearY: near[1] };
  }

  /* the government yield a bond is held against: gy from the file (its price date's curve). A price from the tape's own day also
     gets the live curve's wording; an older one names its day. gy null = no curve for that day, so no spread. A file without the
     column (gy undefined) falls back to the live curve. */
  function govOn(ccy, yrs, pday, gy, meta) {
    const live = govAt(ccy, yrs);
    if (gy === undefined || !live) return live;
    if (!fin(gy)) return null;
    return !pday || pday === (meta && meta.as_of) ? { ...live, y: gy } : { y: gy, day: pday };
  }

  /* ── one decision row per bond (built once per bonds.json load) ── */
  const PERP_Y = 50;
  let ROWS = null, STATS = null;
  function prep(B, spLabel) {
    const C = B.C, g = (r, k) => (C[k] == null ? null : r[C[k]]);
    let noYears = 0, noYield = 0, noDur = 0, noCurve = 0;
    ROWS = B.rows.map((r, i) => {
      const years = g(r, "years"), desc = g(r, "desc") || g(r, "name") || "";
      /* a yield of exactly 0 on a coupon-paying bond is a missing quote (FRNs on the tape), not a 0% return */
      const z = v => (fin(v) && !(v === 0 && g(r, "coupon") > 0) ? v : null), ytm = z(g(r, "ytm")), ytw = z(g(r, "ytw"));
      const ccy = g(r, "ccy") || "USD", kind = g(r, "kind") === "government" ? "gov" : "corp";
      const perp = (fin(years) && years > PERP_Y) || /\bperp/i.test(desc);
      const tenor = !fin(years) ? null : perp || years > 10 ? "long" : years >= 3 ? "mid" : "short";
      const yld = fin(ytw) ? ytw : fin(ytm) ? ytm : null;
      const pday = String(g(r, "px_date") || "").slice(0, 10);
      const gov = fin(years) && !perp ? govOn(ccy, Math.min(years, 30), pday, C.gy != null ? g(r, "gy") : undefined, B.meta) : null;
      const spr = fin(yld) && gov ? (yld - gov.y) * 100 : null;
      const callable = /callable|\bclbl\b|redeemable|\bred (perp|pfd|non)/i.test(desc) || (fin(ytw) && fin(ytm) && ytw < ytm - 0.05);
      const lock = perp ? "perp" : callable ? "call" : "none";
      if (!fin(years)) noYears++;
      if (!fin(yld)) noYield++;
      if (!fin(g(r, "dur"))) noDur++;
      if (!CURVES[ccy]) noCurve++;
      const off = g(r, "official"), dur = g(r, "dur");
      const cush = fin(spr) && fin(dur) && dur >= 0.3 && fin(years) && years >= 0.5 && !perp ? spr / dur : null;
      return {
        i, sym: g(r, "sym"), desc, issuer: g(r, "issuer") || "", fam: g(r, "fam") || g(r, "prefix") || "", kind, ccy,
        country: g(r, "country") || "—", coupon: g(r, "coupon"), maturity: g(r, "maturity"), years, tenor, perp,
        ytm, ytw, yld, cy: g(r, "cy"), price: g(r, "price"), mac: g(r, "mac"), dur: g(r, "dur"), dsrc: g(r, "dur_src"),
        cvx: g(r, "cvx"), dv01: g(r, "dv01"), gs: fin(yld) ? g(r, "gs") : null, gsrc: g(r, "gs_src"), gov, spr, lock,
        frn: /\bFRN\b|float|fltg/i.test(desc), conv: /\bconv/i.test(desc), out: g(r, "out"), rating: off,
        rl: off && spLabel ? spLabel(off) : "", ig: fin(off) && off >= 660 && off < 760, distressed: !!g(r, "distressed"),
        secured: !!g(r, "secured"), venue: g(r, "venue"), pxsrc: g(r, "px_src"), pxdate: pday,
        old: !!pday && !!(B.meta && B.meta.old_before) && pday < B.meta.old_before,
        cush, chg: g(r, "chg"), band: bandOf(off), cten: !fin(years) || perp ? null : years < 3 ? "c3" : years < 7 ? "c7" : years < 12 ? "c12" : "c99",
      };
    });
    STATS = { total: ROWS.length, noYears, noYield, noDur, noCurve, old: ROWS.filter(r => r.old).length, asOf: B.meta && B.meta.as_of, euAsOf: B.meta && B.meta.eu_as_of };
  }

  /* ── state ── */
  const S = { kind: "", tenor: "", ccy: "USD", country: "", grade: "", q: "", sort: "out", dir: -1, shown: 120, open: null, band: "", cten: "", cmode: "med" };
  /* rating × maturity cushion grid (BUILD-DEC2): official rating (S&P scale codes) in six bands, years in four */
  const BANDS = [["aa", "AAA / AA", 720, 760], ["a", "A", 690, 720], ["bbb", "BBB", 660, 690], ["bb", "BB", 630, 660], ["b", "B", 600, 630], ["ccc", "CCC & below", 530, 600]];
  const CTEN = [["c3", "under 3y"], ["c7", "3–7y"], ["c12", "7–12y"], ["c99", "12y +"]];
  const BLAB = Object.fromEntries(BANDS.map(b => [b[0], b[1]])), CLAB = Object.fromEntries(CTEN);
  function bandOf(code) { if (!fin(code)) return null; for (const b of BANDS) if (code >= b[2] && code < b[3]) return b[0]; return null; }
  const KIND = [["corp", "Corporate"], ["gov", "Government & agency"], ["", "Both"]];
  const TENOR = [["", "All tenors"], ["short", "Short < 3y"], ["mid", "Intermediate 3–10y"], ["long", "Long > 10y"]];
  const TLAB = { short: "Short · under 3 years", mid: "Intermediate · 3 to 10 years", long: "Long · over 10 years" };
  const GRADE = [["", "All ratings"], ["ig", "Investment grade"], ["hy", "High yield / NR"]];
  const EXAMPLES = [["Alphabet", "Alphabet", "corp"], ["Apple", "Apple", "corp"], ["Microsoft", "Microsoft", "corp"], ["Oracle", "Oracle", "corp"], ["US agency: Farm Credit", "Federal Farm Credit", "gov"], ["clear", "", null]];

  const match = (r, ignore = "") => {
    if (!ignore.includes("kind") && S.kind && r.kind !== S.kind) return false;
    if (!ignore.includes("tenor") && S.tenor && r.tenor !== S.tenor) return false;
    if (S.ccy && r.ccy !== S.ccy) return false;
    if (S.country && r.country !== S.country) return false;
    if (S.grade === "ig" && !r.ig) return false;
    if (S.grade === "hy" && r.ig) return false;
    if (!ignore.includes("band") && S.band && r.band !== S.band) return false;
    if (!ignore.includes("band") && S.cten && r.cten !== S.cten) return false;
    if (S.q) { const q = S.q.toLowerCase(); if (!(r.issuer.toLowerCase().includes(q) || r.desc.toLowerCase().includes(q) || r.fam.toLowerCase() === q)) return false; }
    return true;
  };

  /* ── plain-English reads (descriptive, never an instruction) ── */
  function lockText(r) {
    if (r.lock === "perp") return "No lock-in in the data, but no maturity date either (perpetual): the only exit is selling at the market price; the issuer may redeem at its option.";
    if (r.lock === "call") return "No lock-in in the data. The issuer looks able to repay early (callable" + (fin(r.ytw) && fin(r.ytm) && r.ytw < r.ytm - 0.05 ? ": yield-to-worst sits below yield-to-maturity" : " per the description") + "); call dates and prices are not in the data.";
    return "No lock-in in the data: a listed bond can be sold before maturity at the market price, liquidity permitting. No call or put terms are in the data.";
  }
  function read(r) {
    const out = [], name = `${esc(r.issuer)} ${cpn(r.coupon)} ${r.maturity ? r.maturity.slice(0, 4) : ""}`.trim();
    if (fin(r.yld)) {
      const w = fin(r.ytw) ? "yield-to-worst" : "yield-to-maturity";
      out.push(`<b>Return.</b> ${name} yields <b>${pct(r.yld)}</b> a year (${w}) if held to ${r.perp ? "its first likely redemption — it has no maturity date" : `${dLong(r.maturity)} (${n(r.years, 1)} years)`} and the issuer pays in full. ` +
        (fin(r.coupon) && fin(r.price) ? `The ${cpn(r.coupon)} coupon on a price of ${n(r.price, 2)} pays ${pct(r.cy)} in cash; ` +
          (r.price < 99.5 ? `the rest is the price pulling up to 100 at maturity.` : r.price > 100.5 ? `the price drifts down to 100 at maturity, so the yield is below the cash coupon.` : `the price is near 100, so yield ≈ coupon.`) : ""));
    } else out.push(`<b>Return.</b> No yield in the data for ${name} (price-only listing).`);
    if (fin(r.dur)) {
      const loss = r.dur * 1, cvxGain = fin(r.cvx) ? 0.5 * r.cvx * 0.0001 * 100 : 0;
      out.push(`<b>Price sensitivity.</b> Modified duration ${n(r.dur, 2)}: if yields rise 1 point (100 bp) the price falls about <b>${n(loss, 1)}%</b>` +
        (fin(r.cvx) ? ` (≈ ${n(loss - cvxGain, 1)}% after convexity ${n(r.cvx, 1)})` : "") + `; a 1-point fall lifts it slightly more. ` +
        (fin(r.mac) ? `Macaulay duration ${n(r.mac, 2)} years is the value-weighted average wait for the cash. ` : "") +
        (fin(r.dv01) ? `DV01 ${n(r.dv01, 3)} price points per bp = about <b>${esc(r.ccy)} ${Math.round(r.dv01 * 10000).toLocaleString("en-US")}</b> per 1M face for each 0.01% move.` : "") +
        (r.dsrc === "calc" ? " <span class=\"dim\">(duration rebuilt from the coupon schedule)</span>" : "") +
        (r.frn ? " <b>Floating-rate note:</b> these figures treat the coupon as fixed; a floating coupon resets with rates, so its true rate sensitivity is far lower — the duration mostly measures spread risk." : ""));
    } else out.push(`<b>Price sensitivity.</b> Duration is not in the data for this bond${r.frn ? " (floating-rate notes reset their coupon, so rate duration is near zero)" : ""}; not estimated here.`);
    if (r.gov && fin(r.spr)) {
      const G = CCY_GOV[r.ccy][1];
      out.push(`<b>Versus government.</b> ` + (r.gov.day ? `On ${dLong(r.gov.day)}, the day of this price, the ${G} curve at ${n(r.years, 1)} years yielded ${pct(r.gov.y)}. ` :
        `The ${G} curve at ${n(r.years, 1)} years yields ${pct(r.gov.y)} (${esc(r.gov.how)}; nearest quoted ${esc(r.gov.near)} ${pct(r.gov.nearY)}). `) +
        (r.kind === "corp" ? `The extra <b>${sbp(r.spr)} bp</b> is the credit spread: what lenders charge for ${esc(r.issuer)}'s default risk and for the bond being less liquid than a ${G} bond.` :
          `${sbp(r.spr)} bp over the ${G} curve: the agency / sovereign premium (credit, liquidity, ${r.ccy === "USD" ? "and for US agencies, any call feature" : "and currency of issue"}).`) +
        (r.spr < 0 ? " A negative spread means it yields less than the government curve at the same maturity — usually a call, a tender, or a stale print." : "") +
        (fin(r.gs) && Math.abs(r.gs - r.spr) > 3 ? ` <span class="dim">(The data's g-spread is ${sbp(r.gs)} bp${r.gsrc === "tv" ? ", TradingView's own figure" : ""}.)</span>` : ""));
    } else if (r.perp) out.push(`<b>Versus government.</b> No maturity, so no matching government tenor.`);
    else if (!CURVES[r.ccy]) out.push(`<b>Versus government.</b> No ${esc(r.ccy)} government curve in the data, so no matched spread.`);
    if (r.old) out.push(`<b>Old price.</b> The last price in the data is from ${dLong(r.pxdate)}. The yield and spread are that day's; ask for a live quote before relying on them.`);
    if (fin(r.years) && r.years < 0.25) out.push(`<b>Caution.</b> Under 3 months to maturity: a few cents of price move swing the annualised yield by whole points, so treat this yield and spread as noisy.`);
    out.push(`<b>Lock-in.</b> ${lockText(r)}`);
    return out.map(s => `<p>${s}</p>`).join("");
  }

  /* ── bucket grid: kind × tenor, medians over the bonds that carry the field ── */
  function bucket(rows) {
    return { n: rows.length, y: median(rows.map(r => r.yld)), s: median(rows.map(r => r.spr)), d: median(rows.map(r => r.dur)),
      m: median(rows.map(r => r.mac)), v: median(rows.map(r => (fin(r.dv01) ? r.dv01 * 10000 : null))), yrs: median(rows.map(r => r.years)) };
  }
  function grid() {
    const base = ROWS.filter(r => r.tenor && !r.perp && match(r, "kind-tenor"));
    const cell = (k, t) => {
      const rows = base.filter(r => r.kind === k && r.tenor === t), b = bucket(rows), on = S.kind === k && S.tenor === t;
      if (!b.n) return `<button class="dz-cell empty${on ? " on" : ""}" data-k="${k}" data-t="${t}"><span class="dz-n">0 bonds</span><span class="dim">none match the filters</span></button>`;
      return `<button class="dz-cell${on ? " on" : ""}" data-k="${k}" data-t="${t}" title="Click to list these bonds">
        <span class="dz-n">${b.n.toLocaleString("en-US")} bond${b.n > 1 ? "s" : ""} · median ${n(b.yrs, 1)}y</span>
        <span class="dz-y">${pct(b.y)}<small>yield</small></span>
        <span class="dz-kv"><span>vs gov <b>${fin(b.s) ? sbp(b.s) + " bp" : "—"}</b></span><span>mod dur <b>${n(b.d, 1)}</b></span><span>Mac <b>${n(b.m, 1)}y</b></span><span>DV01 <b>${fin(b.v) ? Math.round(b.v).toLocaleString("en-US") : "—"}</b> per 1M face</span></span>
        <span class="dz-read">${fin(b.d) ? `+1 pt in yields ≈ −${n(b.d, 1)}% price` : "duration not in data"}</span></button>`;
    };
    const head = `<div class="dz-h"></div>${["short", "mid", "long"].map(t => `<div class="dz-h">${TLAB[t]}</div>`).join("")}`;
    const line = k => `<div class="dz-rl">${k === "corp" ? "Corporate" : "Government &amp; agency"}</div>${["short", "mid", "long"].map(t => cell(k, t)).join("")}`;
    return `<div class="dz-grid">${head}${line("gov")}${line("corp")}</div>`;
  }

  /* ── Treasury / government yardstick: the benchmark curve of the chosen currency ── */
  function yardstick() {
    const ccy = S.ccy && CURVES[S.ccy] ? S.ccy : "USD", p = CURVES[ccy];
    if (!p) return "";
    const lo = Math.min(...p.map(q => q[1])), hi = Math.max(...p.map(q => q[1]));
    const tiles = p.map(q => `<span class="dz-tile" title="${esc(q[3])} · TradingView TVC benchmark yield"><small>${q[2]}</small><b>${n(q[1], 2)}%</b><i style="height:${(6 + (q[1] - lo) / ((hi - lo) || 1) * 22).toFixed(0)}px"></i></span>`).join("");
    return `<div class="dz-yard"><div class="dz-yl"><b>${CCY_GOV[ccy][1]} benchmark yields</b><span class="dim">the yardstick every ${esc(ccy)} bond below is measured against · TVC, as of the bond tape · durations for benchmarks are not in the data</span></div><div class="dz-ts">${tiles}</div></div>`;
  }

  /* ── issuer vs curve chart (one currency): dots = the issuer's bonds, line = the government curve ── */
  function chart(rows) {
    const ccy = S.ccy || (() => { const c = {}; rows.forEach(r => (c[r.ccy] = (c[r.ccy] || 0) + 1)); return Object.keys(c).sort((a, b) => c[b] - c[a])[0]; })();
    const pts = rows.filter(r => r.ccy === ccy && fin(r.yld) && fin(r.years) && !r.perp);
    const gc = CURVES[ccy];
    if (!pts.length || !gc) return "";
    const W = 760, H = 250, L = 44, R = 14, T = 14, Bm = 34;
    const xMax = Math.max(5, Math.ceil(Math.max(...pts.map(r => r.years)) / 5) * 5), cpts = gc.filter(q => q[0] <= xMax + 0.01);
    const ys = pts.map(r => r.yld).concat(cpts.map(q => q[1]));
    let y0 = Math.floor(Math.min(...ys) * 2) / 2 - 0.25, y1 = Math.ceil(Math.max(...ys) * 2) / 2 + 0.25;
    if (y1 - y0 < 1) { y0 -= 0.5; y1 += 0.5; }
    const X = v => L + (v / xMax) * (W - L - R), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - Bm);
    const yt = []; for (let v = Math.ceil(y0 * 2) / 2; v <= y1; v += 0.5) yt.push(v);
    const xt = []; for (let v = 0; v <= xMax; v += xMax > 15 ? 5 : xMax > 6 ? 2 : 1) xt.push(v);
    const grid = yt.map(v => `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="g"/><text x="${L - 6}" y="${(Y(v) + 3.5).toFixed(1)}" text-anchor="end">${v.toFixed(1)}%</text>`).join("") +
      xt.map(v => `<text x="${X(v).toFixed(1)}" y="${H - Bm + 15}" text-anchor="middle">${v}y</text>`).join("");
    const line = cpts.map(q => `${X(q[0]).toFixed(1)},${Y(q[1]).toFixed(1)}`).join(" "), last = cpts[cpts.length - 1];
    const ext = xMax > last[0] + 0.5 ? `<line x1="${X(last[0]).toFixed(1)}" x2="${X(xMax).toFixed(1)}" y1="${Y(last[1]).toFixed(1)}" y2="${Y(last[1]).toFixed(1)}" class="gl ex"/><text x="${X(xMax).toFixed(1)}" y="${(Y(last[1]) + 14).toFixed(1)}" text-anchor="end">${esc(last[2])} held flat beyond ${last[0]}y</text>` : "";
    const sticks = pts.filter(r => r.gov).map(r => `<line x1="${X(r.years).toFixed(1)}" x2="${X(r.years).toFixed(1)}" y1="${Y(r.gov.y).toFixed(1)}" y2="${Y(r.yld).toFixed(1)}" class="st"/>`).join("");
    const dots = pts.map(r => `<circle cx="${X(r.years).toFixed(1)}" cy="${Y(r.yld).toFixed(1)}" r="5" class="dt${S.open === r.sym ? " on" : ""}" data-sym="${esc(r.sym)}"><title>${esc(r.desc)}\n${n(r.years, 2)}y · yield ${n(r.yld, 2)}%${r.gov ? ` · ${CCY_GOV[r.ccy][1]} ${n(r.gov.y, 2)}% · spread ${sbp(r.spr)} bp` : ""}${fin(r.dur) ? ` · mod dur ${n(r.dur, 2)}` : ""}${r.old ? ` · price from ${dLong(r.pxdate)}` : ""}</title></circle>`).join("");
    const gdots = cpts.map(q => `<circle cx="${X(q[0]).toFixed(1)}" cy="${Y(q[1]).toFixed(1)}" r="3" class="gd"><title>${esc(q[3])} ${n(q[1], 2)}%</title></circle>`).join("");
    const lab = S.q ? esc(S.q) : "these bonds";
    return `<div class="dz-chart"><div class="dz-leg"><span><i class="k-dot"></i>${lab} — ${esc(ccy)} bonds (yield-to-worst)</span><span><i class="k-line"></i>${CCY_GOV[ccy][1]} curve</span><span><i class="k-st"></i>gap = spread vs government</span><span class="dim">hover a dot · click to open its read below</span></div>
      <svg viewBox="0 0 ${W} ${H}" class="dz-svg" role="img" aria-label="${lab} bond yields against the ${CCY_GOV[ccy][1]} curve">${grid}<line x1="${L}" x2="${W - R}" y1="${H - Bm}" y2="${H - Bm}" class="ax"/>
      <polyline points="${line}" class="gl"/>${ext}${gdots}${sticks}${dots}<text x="${W - R}" y="${H - 3}" text-anchor="end" class="dim">years to maturity</text></svg></div>`;
  }

  /* ── rating × maturity cushion grid (BUILD-DEC2, benchmark idea #6; Fidelity's yield-by-rating table + a break-even) ──
     cushion = spread ÷ modified duration = bp the spread can widen over a year before the extra yield is used up.
     Median: the cell's median bond. Highest: the single best cushion among bonds ≥ $100M outstanding, not flagged
     distressed, spread under 1,500 bp (one bad print or a defaulted bond would otherwise own every cell). */
  const HI_OK = r => !r.distressed && r.spr <= 1500 && (!fin(r.out) || r.out >= 1e8);
  function cushCells() {
    const base = ROWS.filter(r => r.kind === "corp" && fin(r.cush) && r.band && r.cten && match(r, "kind-tenor-grade-band"));
    const cells = {};
    for (const r of base) (cells[r.band + "|" + r.cten] ||= []).push(r);
    const out = {};
    for (const [k, rows] of Object.entries(cells)) {
      const hi = rows.filter(HI_OK).reduce((a, r) => (!a || r.cush > a.cush ? r : a), null);
      out[k] = { n: rows.length, c: median(rows.map(r => r.cush)), s: median(rows.map(r => r.spr)), d: median(rows.map(r => r.dur)), hi };
    }
    return { out, base };
  }
  function cushLede(out) {
    const ok = (b, t) => out[b + "|" + t] && out[b + "|" + t].n >= 50 ? out[b + "|" + t] : null;   // the lede only reads well-filled cells
    let big = null, step = null;
    for (const [k, v] of Object.entries(out)) if (v.n >= 10 && (!big || v.n > big[1].n)) big = [k, v];
    for (const [t] of CTEN) for (let i = 1; i < BANDS.length; i++) {
      const a = ok(BANDS[i - 1][0], t), b = ok(BANDS[i][0], t);
      if (a && b && a.c > 0 && b.c / a.c > (step ? step.x : 0)) step = { x: b.c / a.c, a, b, from: BANDS[i - 1][1], to: BANDS[i][1], t };
    }
    const parts = [];
    if (big) { const [b, t] = big[0].split("|"), v = big[1]; parts.push(`The most common bond here, <b>${BLAB[b]} ${CLAB[t]}</b>, pays <b>${Math.round(v.s)} bp</b> over government bonds and absorbs <b>${Math.round(v.c)} bp</b> of widening in a year before that extra yield is gone`); }
    if (step) parts.push(`the cheapest step down in rating is <b>${step.from} → ${step.to} ${CLAB[step.t]}</b>: cushion ${Math.round(step.a.c)} → <b>${Math.round(step.b.c)} bp</b> (${step.x.toFixed(1)}×)`);
    return parts.length ? parts.join("; ") + "." : "No rated corporate bonds match these filters.";
  }
  function cushion() {
    const { out, base } = cushCells();
    const hiMode = S.cmode === "hi";
    const vals = Object.values(out).map(v => (hiMode ? v.hi && v.hi.cush : v.c)).filter(v => fin(v) && v > 0);
    const lmax = Math.log(Math.max(10, ...vals)), lmin = Math.log(Math.max(1, Math.min(...vals, 50)));
    const asOf = STATS.asOf;
    const head = `<div class="cz-h"></div>${CTEN.map(([, l]) => `<div class="cz-h">${l}</div>`).join("")}`;
    const rows = BANDS.map(([b, lab]) => {
      const br = base.filter(r => r.band === b && r.pxdate === asOf && fin(r.chg)), up = br.filter(r => r.chg > 0).length, dn = br.filter(r => r.chg < 0).length;
      const bw = br.length ? `<span class="cz-br" title="${lab}: ${up.toLocaleString("en-US")} bonds up, ${dn.toLocaleString("en-US")} down on ${asOf} (FINRA-listed bonds with a price that session)"><i class="up" style="width:${(up / br.length * 100).toFixed(0)}%"></i><i class="dn" style="width:${(dn / br.length * 100).toFixed(0)}%"></i></span><small>▲${Math.round(up / br.length * 100)}% ▼${Math.round(dn / br.length * 100)}%</small>` : "";
      const cells = CTEN.map(([t, tl]) => {
        const v = out[b + "|" + t], on = S.band === b && S.cten === t;
        if (!v) return `<div class="cz-c empty">—</div>`;
        const val = hiMode ? v.hi && v.hi.cush : v.c;
        const k = fin(val) && val > 0 ? Math.max(0, Math.min(1, (Math.log(val) - lmin) / ((lmax - lmin) || 1))) : 0;
        const thin = v.n < 10;
        const sub = hiMode ? (v.hi ? `${esc(v.hi.issuer.split(/[ ,]/)[0].slice(0, 12))} · ${Math.round(v.hi.spr)} bp` : "no bond qualifies")
          : `${Math.round(v.s)} bp · ${v.n.toLocaleString("en-US")}`;
        const tip = hiMode && v.hi ? `${v.hi.desc}\ncushion ${Math.round(v.hi.cush)} bp = spread ${Math.round(v.hi.spr)} bp ÷ mod dur ${n(v.hi.dur, 2)}\nclick to open this bond`
          : `${lab} ${tl}: ${v.n} bonds\nmedian spread ${Math.round(v.s)} bp, median mod dur ${n(v.d, 1)}\nmedian cushion ${Math.round(v.c)} bp of widening a year${thin ? "\nthin: under 10 bonds" : ""}\nclick to list them`;
        return `<button class="cz-c${on ? " on" : ""}${thin ? " thin" : ""}${k > 0.62 ? " dk" : ""}" data-cb="${b}" data-ct="${t}"${hiMode && v.hi ? ` data-csym="${esc(v.hi.sym)}"` : ""} style="--k:${(8 + k * 82).toFixed(0)}%" title="${esc(tip)}">
          <b>${fin(val) ? Math.round(val).toLocaleString("en-US") : "—"}<small> bp</small></b><span>${sub}</span>${thin ? '<em>thin</em>' : ""}</button>`;
      }).join("");
      return `<div class="cz-rl"><b>${lab}</b>${bw}</div>${cells}`;
    }).join("");
    const pill = S.band || S.cten ? `<button class="cz-clear" data-cclear="1">${esc([BLAB[S.band], CLAB[S.cten]].filter(Boolean).join(" · "))} ✕</button>` : "";
    const nb = base.filter(r => r.pxdate === asOf && fin(r.chg)), up = nb.filter(r => r.chg > 0).length, dn = nb.filter(r => r.chg < 0).length;
    return `<p class="cz-lede">${cushLede(out)}</p>
      <div class="cz-ctl"><span class="dz-chips" role="group" aria-label="cell value"><button data-cmode="med" class="${!hiMode ? "on" : ""}">Median</button><button data-cmode="hi" class="${hiMode ? "on" : ""}">Highest</button></span>
        <span class="cz-key"><i></i>less cushion · more <i class="hi"></i></span>${pill}<span class="dim">${base.length.toLocaleString("en-US")} corporate bonds · ${hiMode ? "best single bond per cell (click opens it)" : "big number = median cushion, bp of widening a year · then median spread · bond count"}</span></div>
      <div class="cz-grid">${head}${rows}</div>
      <p class="note cz-foot"><b>Cushion</b> = spread over the same-currency government yield ÷ modified duration: a bond paying 100 bp with duration 4 can see its spread widen 25 bp over a year before it earns no more than the government bond. Bonds with under 6 months left are left out (their duration is near zero, so the ratio explodes). <b>Highest</b> = the best single bond per cell among issues ≥ $100M outstanding, not flagged distressed, spread under 1,500 bp. <b>Breadth</b> (bar under each rating): bonds whose price rose vs fell in the latest session (${esc(asOf || "—")}): ${up.toLocaleString("en-US")} up, ${dn.toLocaleString("en-US")} down across this grid. Bond list, identifiers and TRACE prints: <b>FINRA</b> (via TradingView); latest-session prices: IBKR marks; ratings: the official (S&amp;P-scale) rating. Descriptive only.</p>`;
  }

  /* ── rate path (BUILD-DEC2, benchmark idea #3): web/fedpath.js draws it; buckets follow the page's filters (USD) ── */
  let FED = null, FEDP = null;
  const ensureFed = () => (FEDP ||= fetch("data/fed_path.json").then(r => (r.ok ? r.json() : null)).catch(() => null).then(d => (FED = d)));
  function fedBuckets() {
    if (!FED || !window.FedPath) return null;
    const base = ROWS.filter(r => r.ccy === "USD" && r.tenor && !r.perp && fin(r.dur) && match(r, "kind-tenor-band"));
    const out = [];
    for (const k of ["gov", "corp"]) for (const t of ["short", "mid", "long"]) {
      const rows = base.filter(r => r.kind === k && r.tenor === t);
      if (rows.length < 3) continue;
      const d = median(rows.map(r => r.dur)), y = median(rows.map(r => r.years));
      out.push({ key: k + "-" + t, label: `${k === "gov" ? "Gov & agency" : "Corporate"} ${t === "short" ? "< 3y" : t === "mid" ? "3–10y" : "> 10y"}`, group: S.q ? `${S.q} · USD bonds` : "Decide buckets · USD", n: rows.length, dur: d, years: y, beta: window.FedPath.betaAt(FED, y) });
    }
    return out.concat((FED.buckets || []).filter(b => b.group === "Treasury benchmark"));
  }
  function drawFed() {
    const el = MAIN && MAIN.querySelector("#dz-fed");
    if (!el || !window.FedPath) return;
    if (!FED) { el.innerHTML = '<p class="dim">loading the rate path…</p>'; ensureFed().then(() => { if (FED) drawFed(); else el.innerHTML = '<p class="dim">Rate path not available (data/fed_path.json missing).</p>'; }); return; }
    window.FedPath.render(el, FED, { key: "decide", buckets: fedBuckets(), noHead: false,
      bucketNote: S.ccy && S.ccy !== "USD" ? `the Fed path moves USD rates — showing USD bonds (your filter is ${esc(S.ccy)})` : "medians of the bonds your filters select · plus Treasury benchmarks",
      more: ` · public page: <a href="/macro/fed-path/" target="_blank" rel="noopener">markets.digantdc.com/macro/fed-path/</a>` });
  }

  /* ── the table ── */
  const LOCK = { none: ["none in data", "No lock-in in the data; sellable before maturity at the market price, liquidity permitting. No call/put terms in the data."],
    call: ["callable?", "Inferred: yield-to-worst below yield-to-maturity, or 'callable/redeemable' in the description. Call dates are not in the data. No lock-in on the holder."],
    perp: ["perpetual", "No maturity date: exit only by selling; issuer may redeem."] };
  const COLS = [
    ["bond", "Bond", "Issuer, coupon and maturity; click a row for the plain-English read", r => r.desc],
    ["kind", "Type", "Government & agency or corporate (TradingView's classification)", r => r.kind],
    ["country", "Country", "Issuer's country (TradingView)", r => r.country],
    ["ccy", "Ccy", "Currency of the bond — compare yields only within one currency", r => r.ccy],
    ["rl", "Rating", "Official (S&P-scale) rating the page uses elsewhere", r => r.rating],
    ["years", "Years", "Years to maturity (tenure left)", r => (r.perp ? 999 : r.years)],
    ["coupon", "Cpn", "Annual coupon, %", r => r.coupon],
    ["ytm", "YTM", "Yield to maturity, %", r => r.ytm],
    ["ytw", "YTW", "Yield to worst (lower of yield to maturity and to any call), %", r => r.ytw],
    ["mac", "Mac", "Macaulay duration, years: value-weighted average wait for the cash", r => r.mac],
    ["dur", "Mod dur", "Modified duration: ≈ % price change for a 1-point yield move", r => r.dur],
    ["cvx", "Cvx", "Convexity: the curvature that trims losses and adds to gains on big moves", r => r.cvx],
    ["dv01", "DV01 /1M", "Value of 1 bp per 1M face, in the bond's own currency (= DV01 price points × 10,000)", r => r.dv01],
    ["govy", "Gov yld", "Same-currency government yield at the bond's own maturity on the day of its price (linear between TVC tenors)", r => r.gov && r.gov.y],
    ["spr", "vs gov bp", "Bond yield (YTW, else YTM) minus that government yield, basis points", r => r.spr],
    ["cush", "Cushion bp", "Spread ÷ modified duration: how many bp the spread can widen over a year before the extra yield over government bonds is gone (bonds with 6+ months left)", r => r.cush],
    ["gs", "G-spr bp", "The data's g-spread (pipeline/build.py spread_check; TradingView's when they agree within 75 bp)", r => r.gs],
    ["out", "Size", "Amount outstanding (USD) — a rough liquidity guide; traded volume is not in this tape", r => r.out],
    ["lock", "Lock-in", "From the data only — see the note under the table", r => r.lock],
  ];
  const PX_SRC = { ibkr_mid: "middle of bid and ask", ibkr_bid: "bid only", ibkr_bar: "bid only", last_trade: "last trade" };
  function rowHTML(r) {
    const on = S.open === r.sym;
    const tr = `<tr class="${on ? "on" : ""}" data-sym="${esc(r.sym)}">
      <td class="l bn"><div><span class="bnm"><b>${esc(r.issuer)}</b> <span class="dim">${esc(r.desc.replace(r.issuer, "").replace(/^[\s,.]+/, "").slice(0, 46))}</span></span>${r.distressed ? ' <span class="dz-chip red">distressed</span>' : ""}${r.secured ? ' <span class="dz-chip">secured</span>' : ""}${r.frn ? ' <span class="dz-chip">FRN</span>' : ""}${fin(r.years) && r.years < 0.25 ? ' <span class="dz-chip" title="Under 3 months to maturity: a tiny price change swings the yield, so yields and spreads here are noisy">&lt;3M</span>' : ""}${r.conv ? ' <span class="dz-chip">conv</span>' : ""}${r.old ? ` <span class="dz-chip old" title="Last price is from ${dLong(r.pxdate)}, not the latest session. The spread compares it with that day's government curve.">old price · ${dLong(r.pxdate).replace(/ \d{4}$/, "")}</span>` : ""}</div></td>
      <td class="l">${r.kind === "gov" ? "Gov/agency" : "Corp"}</td><td class="l">${esc(r.country)}</td><td class="l">${esc(r.ccy)}</td><td class="l">${esc(r.rl) || NA}</td>
      <td>${r.perp ? "perp" : n(r.years, 1)}</td><td>${n(r.coupon, 3)}</td><td>${pct(r.ytm)}</td><td>${pct(r.ytw)}</td>
      <td>${n(r.mac, 2)}</td><td>${n(r.dur, 2)}${r.dsrc === "calc" ? '<span class="dim" title="rebuilt from the coupon schedule">≈</span>' : ""}</td><td>${n(r.cvx, 1)}</td><td>${fin(r.dv01) ? Math.round(r.dv01 * 10000).toLocaleString("en-US") : NA}</td>
      <td title="${r.gov ? esc(`${CCY_GOV[r.ccy][1]} at ${n(r.years, 2)}y` + (r.gov.day ? ` on ${dLong(r.gov.day)}` : `: ${r.gov.how}; nearest quoted ${r.gov.near} ${r.gov.nearY.toFixed(3)}%`)) : ""}">${r.gov ? pct(r.gov.y) : NA}</td>
      <td class="sp ${fin(r.spr) ? (r.spr < 0 ? "neg" : "") : ""}">${fin(r.spr) ? sbp(r.spr) : NA}</td><td>${fin(r.cush) ? Math.round(r.cush).toLocaleString("en-US") : NA}</td><td class="dim">${fin(r.gs) ? sbp(r.gs) : NA}</td>
      <td>${bigM(r.out)}</td><td class="l"><span class="dz-lock ${r.lock}" title="${esc(LOCK[r.lock][1])}">${LOCK[r.lock][0]}</span></td></tr>`;
    return on ? tr + `<tr class="dz-read-row"><td colspan="${COLS.length}"><div class="dz-readbox">${read(r)}<p class="dim">Descriptive only — not a recommendation or an order. Price ${n(r.price, 3)} (${esc(PX_SRC[r.pxsrc] || (r.venue === "FINRA" ? "last trade" : "exchange price"))}, ${dLong(r.pxdate)}) · ${esc(r.venue || "")} · ${esc(r.sym)}</p></div></td></tr>` : tr;
  }
  function table(rows) {
    const col = COLS.find(c => c[0] === S.sort) || COLS[5];
    const key = col[3], dir = S.dir;
    const sorted = rows.slice().sort((a, b) => {
      const x = key(a), y = key(b), nx = x == null || x === "", ny = y == null || y === "";
      if (nx || ny) return nx - ny;
      return (typeof x === "string" ? x.localeCompare(y) : x - y) * dir;
    });
    const head = COLS.map(c => `<th class="${["bond", "kind", "country", "ccy", "rl", "lock"].includes(c[0]) ? "l" : ""}${S.sort === c[0] ? " s" : ""}" data-s="${c[0]}" title="${esc(c[2])}">${c[1]}${S.sort === c[0] ? (S.dir > 0 ? " ▲" : " ▼") : ""}</th>`).join("");
    const body = sorted.slice(0, S.shown).map(rowHTML).join("");
    const more = sorted.length > S.shown ? `<button class="dz-more">show ${Math.min(120, sorted.length - S.shown)} more of ${(sorted.length - S.shown).toLocaleString("en-US")}</button>` : "";
    return `<div class="dz-scroll"><table class="dz-t"><thead><tr>${head}</tr></thead><tbody>${body || `<tr><td colspan="${COLS.length}" class="l dim">No bonds match these filters.</td></tr>`}</tbody></table></div>${more}`;
  }

  /* ── page ── */
  let MAIN = null;
  function chips(key, opts) {
    return `<span class="dz-chips">${opts.map(([v, l]) => `<button data-${key}="${esc(v)}" class="${S[key] === v ? "on" : ""}">${esc(l)}</button>`).join("")}</span>`;
  }
  function select(key, vals, all) {
    return `<select data-sel="${key}"><option value="">${all}</option>${vals.map(v => `<option${S[key] === v ? " selected" : ""}>${esc(v)}</option>`).join("")}</select>`;
  }
  function verdict(rows) {
    const corp = rows.filter(r => r.kind === "corp"), gs = median(corp.map(r => r.spr)), y = median(rows.map(r => r.yld)), d = median(rows.map(r => r.dur));
    const what = S.q ? `<b>${esc(S.q)}</b>` : S.kind === "gov" ? "Government &amp; agency bonds" : S.kind === "corp" ? "Corporate bonds" : "Bonds";
    if (!rows.length) return `${what}: none match these filters.`;
    return `${what}${S.ccy ? ` in ${esc(S.ccy)}` : ""}${S.tenor ? `, ${TLAB[S.tenor].toLowerCase()}` : ""}${S.band ? `, rated ${BLAB[S.band]}` : ""}${S.cten ? `, ${CLAB[S.cten]} to maturity` : ""}: <b>${rows.length.toLocaleString("en-US")}</b> bonds, median yield <b>${pct(y)}</b>` +
      (fin(d) ? `, median modified duration <b>${n(d, 1)}</b> (a 1-point rise in yields ≈ −${n(d, 1)}% price)` : "") +
      (fin(gs) ? `; corporates pay a median <b>${sbp(gs)} bp</b> over the same-maturity government bond — that gap is the credit spread.` : ".");
  }
  function draw() {
    if (!MAIN || !MAIN.querySelector("#dz-root")) return;
    const rows = ROWS.filter(r => match(r));
    const ccys = [...new Set(ROWS.map(r => r.ccy))].sort(), countries = [...new Set(ROWS.filter(r => !S.ccy || r.ccy === S.ccy).map(r => r.country))].sort();
    const famSet = new Set(rows.map(r => r.fam));
    const root = MAIN.querySelector("#dz-root");
    root.innerHTML = `
      <section class="verdict"><h1>${verdict(rows)}</h1>
        <p class="method">Grouped by type and years to maturity · yield = YTW where present, else YTM · spread = that yield minus the same-currency government yield at the bond's own maturity on the day of its price (TVC tenors, linear between) · durations, convexity and DV01 are the pipeline's (≈ = rebuilt from the coupon schedule) · US prices ${esc(STATS.asOf || "—")}${STATS.euAsOf ? ` · European prices ${esc(STATS.euAsOf)}` : ""}. Descriptive only — no orders.</p></section>
      <section class="card"><div class="dz-ctl">
        <input type="search" id="dz-q" placeholder="issuer, ticker or description" value="${esc(S.q)}">
        <span class="dz-ex">${EXAMPLES.map(([l, q, k]) => `<button data-ex="${esc(q)}" data-exk="${k || ""}" class="${S.q === q ? "on" : ""}">${esc(l)}</button>`).join("")}</span>
        <span class="sep"></span>${chips("kind", KIND)}<span class="sep"></span>${chips("tenor", TENOR)}<span class="sep"></span>${chips("grade", GRADE)}
        <span class="sep"></span><label>currency ${select("ccy", ccys, "all")}</label><label>country ${select("country", countries, "all")}</label>
        <span class="count">${rows.length.toLocaleString("en-US")} bonds</span></div>
        ${yardstick()}
        <h3 class="dz-sub">Where the yield and the risk sit <span class="cnt">medians · click a box to list it · same filters as the table except type and tenor · perpetuals left out</span></h3>
        ${grid()}</section>
      <section class="card"><h3>Rate path: what the futures price, meeting by meeting <span class="cnt">CBOT 30-Day Fed Funds futures · implied rate, odds and the price hit for each bucket</span></h3><div id="dz-fed"></div></section>
      <section class="card"><h3>Credit cushion by rating × maturity <span class="cnt">spread ÷ duration = bp of widening a bond can absorb in a year · click a cell to list it</span></h3>${cushion()}</section>
      ${S.q && famSet.size <= 3 ? `<section class="card"><h3>${esc(S.q)} against the government curve <span class="cnt">each dot one bond; the vertical gap to the line is its spread</span></h3>${chart(rows)}</section>` : ""}
      <section class="card"><h3>Bonds <span class="cnt">${rows.length.toLocaleString("en-US")} · click a row for the plain-English read · click a header to sort</span></h3>
        ${table(rows)}
        <p class="note dz-foot"><b>Lock-in.</b> None of these bonds carries a holding lock-in in the data: listed bonds can be sold any trading day at the market price, liquidity permitting — holding to maturity is what earns the quoted yield; selling earlier earns whatever the price is then. The data has no call or put schedule: "callable?" is inferred from yield-to-worst below yield-to-maturity or "callable / redeemable" in the description; "perpetual" bonds have no maturity date.
        <br><b>Gaps.</b> ${STATS.noYears.toLocaleString("en-US")} of ${STATS.total.toLocaleString("en-US")} bonds have no maturity in years (left out of the tenor boxes) · ${STATS.noYield.toLocaleString("en-US")} have no yield (price-only listings) · ${STATS.noDur.toLocaleString("en-US")} have no duration, convexity or DV01 (shown as —, not estimated) · ${STATS.noCurve.toLocaleString("en-US")} are in a currency with no government curve in the data (no matched spread) · ${STATS.old.toLocaleString("en-US")} have a price more than 5 days old (tagged, and compared with that day's government yield) · traded volume is not in this tape, so size outstanding stands in for liquidity.</p></section>`;
    drawFed();
  }

  function wire() {
    MAIN.addEventListener("click", e => {
      const t = e.target;
      if (!t.closest || !t.closest("#dz-root")) return;
      const b = t.closest("button");
      if (b && b.closest("#dz-root")) {
        if (b.dataset.ex != null) { S.q = b.dataset.ex; if (b.dataset.exk) S.kind = b.dataset.exk; [S.sort, S.dir] = S.q ? ["years", 1] : ["out", -1]; S.shown = 120; S.open = null; return draw(); }
        for (const k of ["kind", "tenor", "grade"]) if (b.dataset[k] != null) { S[k] = b.dataset[k]; S.shown = 120; return draw(); }
        if (b.dataset.cmode) { S.cmode = b.dataset.cmode; return draw(); }
        if (b.dataset.cclear) { S.band = ""; S.cten = ""; S.shown = 120; return draw(); }
        if (b.dataset.cb) {
          S.band = b.dataset.cb; S.cten = b.dataset.ct; S.kind = "corp"; S.tenor = ""; S.grade = ""; S.shown = 120;
          if (b.dataset.csym) { S.open = b.dataset.csym; [S.sort, S.dir] = ["cush", -1]; } else { S.open = null; [S.sort, S.dir] = ["cush", -1]; }
          draw();
          const tgt = S.open ? MAIN.querySelector(`tr[data-sym="${CSS.escape(S.open)}"]`) : MAIN.querySelector("table.dz-t");
          (tgt || MAIN.querySelector("table.dz-t"))?.scrollIntoView({ behavior: "smooth", block: S.open ? "center" : "start" });
          return;
        }
        if (b.classList.contains("dz-cell")) { S.kind = b.dataset.k; S.tenor = b.dataset.t; S.band = ""; S.cten = ""; S.shown = 120; draw(); MAIN.querySelector("table.dz-t")?.scrollIntoView({ behavior: "smooth", block: "start" }); return; }
        if (b.classList.contains("dz-more")) { S.shown += 120; return draw(); }
      }
      const th = t.closest("th[data-s]");
      if (th) { const k = th.dataset.s; if (S.sort === k) S.dir = -S.dir; else { S.sort = k; S.dir = ["bond", "kind", "country", "ccy", "rl", "years", "lock"].includes(k) ? 1 : -1; } return draw(); }
      const dot = t.closest("circle[data-sym]"), tr = t.closest("tr[data-sym]");
      const sym = (dot || tr) && (dot || tr).dataset.sym;
      if (sym) {
        S.open = S.open === sym ? null : sym;
        if (dot && S.open) {   // make sure the opened bond is in the visible slice
          const rows = ROWS.filter(r => match(r)); if (rows.length > S.shown) S.shown = rows.length;
        }
        draw();
        if (dot && S.open) MAIN.querySelector(`tr[data-sym="${CSS.escape(sym)}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
    MAIN.addEventListener("change", e => {
      const s = e.target.closest && e.target.closest("#dz-root select[data-sel]");
      if (s) { S[s.dataset.sel] = s.value; if (s.dataset.sel === "ccy") S.country = ""; S.shown = 120; draw(); }
    });
    let h;
    MAIN.addEventListener("input", e => {
      if (e.target.id !== "dz-q") return;
      clearTimeout(h);
      h = setTimeout(() => { S.q = e.target.value.trim(); S.shown = 120; S.open = null; draw(); const q = MAIN.querySelector("#dz-q"); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } }, 250);
    });
  }

  let WIRED = null;
  function mount(main, route, ctx) {
    MAIN = main;
    const hp = new URLSearchParams(location.hash.replace(/^#/, ""));
    for (const k of ["q", "kind", "tenor", "ccy", "country", "grade", "open", "band", "cten", "cmode"]) if (hp.has(k)) S[k] = hp.get(k);
    if (hp.has("q")) [S.sort, S.dir] = S.q ? ["years", 1] : ["out", -1];
    main.innerHTML = `<div id="dz-root"><div class="loading">loading bonds.json (10 MB, parsed once)…</div></div>`;
    if (WIRED !== main) { wire(); WIRED = main; }
    Promise.resolve(ctx.ensureBonds()).then(B => {
      if (!main.querySelector("#dz-root")) return;
      if (!B) { main.querySelector("#dz-root").innerHTML = '<div class="empty pad">bonds.json missing — run pipeline/build.py.</div>'; return; }
      if (!ROWS) { buildCurves(ctx.curve); prep(B, ctx.spLabel); }
      draw();
    });
    return true;
  }

  const css = `
  #dz-root .dz-ctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:12px}
  #dz-root .dz-ctl input[type=search]{width:220px;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--panel2);color:var(--text)}
  #dz-root .dz-ctl select{padding:3px 4px;border:1px solid var(--line);border-radius:6px;background:var(--panel2);color:var(--text);max-width:170px}
  #dz-root .dz-ctl label{color:var(--muted);display:inline-flex;gap:4px;align-items:center}
  #dz-root .dz-ctl .count{margin-left:auto;color:var(--muted);font-family:var(--mono)}
  #dz-root .dz-ctl .sep{width:1px;height:18px;background:var(--line)}
  #dz-root .dz-chips,#dz-root .dz-ex{display:inline-flex;gap:3px;flex-wrap:wrap}
  #dz-root .dz-chips button,#dz-root .dz-ex button{padding:3px 9px;border:1px solid var(--line);border-radius:999px;background:transparent;color:var(--muted);font-size:11.5px;cursor:pointer}
  #dz-root .dz-chips button.on,#dz-root .dz-ex button.on{background:var(--accent);border-color:var(--accent);color:#fff}
  #dz-root .dz-ex button{border-style:dashed}
  #dz-root .dz-yard{margin:12px 0 4px;display:flex;gap:16px;align-items:flex-end;flex-wrap:wrap}
  #dz-root .dz-yl{display:flex;flex-direction:column;gap:2px;font-size:12px;max-width:260px}.dz-yl .dim{font-size:11px}
  #dz-root .dz-ts{display:flex;gap:4px;align-items:flex-end;flex-wrap:wrap}
  #dz-root .dz-tile{display:flex;flex-direction:column;align-items:center;min-width:46px;font-family:var(--mono);font-size:11.5px}
  #dz-root .dz-tile small{color:var(--muted);font-size:10px}#dz-root .dz-tile i{display:block;width:30px;background:var(--accent);opacity:.55;border-radius:4px 4px 0 0;margin-top:3px}
  #dz-root .dz-sub{margin:14px 0 6px}
  #dz-root .dz-grid{display:grid;grid-template-columns:130px repeat(3,minmax(0,1fr));gap:6px}
  #dz-root .dz-h{font-size:11px;color:var(--muted);font-weight:600;padding:0 4px}
  #dz-root .dz-rl{font-size:12px;font-weight:600;align-self:center}
  #dz-root .dz-cell{display:flex;flex-direction:column;gap:3px;text-align:left;padding:9px 11px;border:1px solid var(--line);border-radius:8px;background:var(--panel2);color:var(--text);cursor:pointer;font:inherit}
  #dz-root .dz-cell:hover{border-color:var(--line2)}#dz-root .dz-cell.on{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
  #dz-root .dz-cell.empty{opacity:.55}
  #dz-root .dz-n{font-size:11px;color:var(--muted)}
  #dz-root .dz-y{font-size:22px;font-weight:650;font-family:var(--mono);letter-spacing:-.5px}#dz-root .dz-y small{font-size:11px;font-weight:400;color:var(--muted);margin-left:5px;font-family:inherit;letter-spacing:0}
  #dz-root .dz-kv{display:flex;flex-wrap:wrap;gap:3px 12px;font-size:11.5px;color:var(--muted)}#dz-root .dz-kv b{color:var(--text);font-family:var(--mono);font-weight:600}
  #dz-root .dz-read{font-size:11.5px;color:var(--text)}
  #dz-root .dz-chart{overflow-x:auto}
  #dz-root .dz-leg{display:flex;gap:14px;flex-wrap:wrap;font-size:11.5px;color:var(--muted);margin:2px 0 4px;align-items:center}
  #dz-root .dz-leg i{display:inline-block;margin-right:5px;vertical-align:middle}
  #dz-root .k-dot{width:9px;height:9px;border-radius:50%;background:var(--accent)}#dz-root .k-line{width:18px;height:2px;background:var(--muted)}#dz-root .k-st{width:2px;height:12px;background:var(--amber)}
  #dz-root .dz-svg{width:100%;max-width:900px;height:auto;display:block}
  #dz-root .dz-svg text{font-size:10.5px;fill:var(--muted);font-family:var(--mono)}
  #dz-root .dz-svg .g{stroke:var(--line);stroke-width:1}#dz-root .dz-svg .ax{stroke:var(--line2)}
  #dz-root .dz-svg .gl{fill:none;stroke:var(--muted);stroke-width:2}#dz-root .dz-svg .gl.ex{stroke-dasharray:4 4}#dz-root .dz-svg .gd{fill:var(--muted)}
  #dz-root .dz-svg .st{stroke:var(--amber);stroke-width:2;opacity:.8}
  #dz-root .dz-svg .dt{fill:var(--accent);stroke:var(--panel);stroke-width:2;cursor:pointer}#dz-root .dz-svg .dt:hover,#dz-root .dz-svg .dt.on{r:7;fill:var(--violet)}
  #dz-root .dz-scroll{overflow-x:auto;max-height:70vh;overflow-y:auto}
  #dz-root table.dz-t{border-collapse:collapse;width:100%;font-size:12px;font-variant-numeric:tabular-nums}
  #dz-root .dz-t th{position:sticky;top:0;background:var(--panel);color:var(--muted);font-weight:600;text-align:right;padding:5px 7px;border-bottom:1px solid var(--line);white-space:nowrap;cursor:pointer;user-select:none}
  #dz-root .dz-t th.s{color:var(--text)}#dz-root .dz-t .l{text-align:left}
  #dz-root .dz-t td{text-align:right;padding:5px 7px;border-bottom:1px solid var(--line);white-space:nowrap}
  #dz-root .dz-t td.bn{max-width:300px;overflow:hidden}#dz-root .dz-t td.bn>div{display:flex;align-items:center}
  #dz-root .dz-t td.bn .bnm{min-width:90px;overflow:hidden;text-overflow:ellipsis}#dz-root .dz-t td.bn .dz-chip{flex:none}   /* a long name is cut, its tags never */
  #dz-root .dz-t tbody tr[data-sym]{cursor:pointer}#dz-root .dz-t tbody tr[data-sym]:hover,#dz-root .dz-t tbody tr.on{background:var(--panel2)}
  #dz-root .dz-t td.sp{font-weight:600}
  #dz-root .dz-read-row td{text-align:left;white-space:normal;background:var(--panel2);padding:0}
  #dz-root .dz-readbox{padding:8px 14px 6px;border-left:3px solid var(--accent);max-width:120ch;font-size:12.5px;line-height:1.55}
  #dz-root .dz-readbox p{margin:0 0 6px}
  #dz-root .dz-chip{font-size:10px;padding:0 5px;border-radius:5px;border:1px solid var(--line2);color:var(--muted);margin-left:3px}#dz-root .dz-chip.red{border-color:var(--red);color:var(--red)}#dz-root .dz-chip.old{border-color:var(--amber);color:var(--amber)}
  #dz-root .dz-lock{font-size:10.5px;padding:1px 6px;border-radius:5px;background:var(--panel2);color:var(--muted)}
  #dz-root .dz-lock.call{color:var(--amber);border:1px solid var(--amber)}#dz-root .dz-lock.perp{color:var(--violet);border:1px solid var(--violet)}
  #dz-root .dz-more{margin:8px 0 0;padding:4px 12px;border:1px solid var(--line);border-radius:6px;background:var(--panel2);color:var(--text);cursor:pointer}
  #dz-root .dz-foot{margin-top:10px}
  @media (max-width:900px){#dz-root .dz-grid{grid-template-columns:1fr}#dz-root .dz-h{display:none}}
  #dz-root .cz-lede{margin:0 0 8px;font-size:13.5px;line-height:1.5}
  #dz-root .cz-ctl{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;font-size:11.5px;margin:0 0 8px}
  #dz-root .cz-key{display:inline-flex;align-items:center;gap:5px;color:var(--muted)}#dz-root .cz-key i{width:14px;height:10px;border-radius:2px;background:color-mix(in srgb,var(--accent) 10%,var(--panel))}#dz-root .cz-key i.hi{background:color-mix(in srgb,var(--accent) 88%,var(--panel))}
  #dz-root .cz-clear{padding:2px 9px;border:1px solid var(--accent);border-radius:999px;background:transparent;color:var(--accent);font-size:11.5px;cursor:pointer}
  #dz-root .cz-grid{display:grid;grid-template-columns:minmax(78px,130px) repeat(4,minmax(0,1fr));gap:4px}
  #dz-root .cz-h{font-size:11px;color:var(--muted);font-weight:600;text-align:center;padding:0 2px}
  #dz-root .cz-rl{display:flex;flex-direction:column;justify-content:center;gap:2px;font-size:12px;min-width:0}#dz-root .cz-rl small{font-size:9.5px;color:var(--muted);white-space:nowrap}
  #dz-root .cz-br{display:flex;height:5px;border-radius:3px;overflow:hidden;background:var(--track);max-width:90px;gap:1px}#dz-root .cz-br i{display:block;height:100%}#dz-root .cz-br .up{background:var(--green)}#dz-root .cz-br .dn{background:var(--red)}
  #dz-root .cz-c{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;min-height:56px;padding:5px 3px;border:1px solid transparent;border-radius:6px;background:color-mix(in srgb,var(--accent) var(--k),var(--panel));color:var(--text);cursor:pointer;font:inherit;min-width:0}
  #dz-root .cz-c.dk{color:#fff}#dz-root .cz-c.dk span{color:rgba(255,255,255,.85)}
  #dz-root .cz-c b{font:650 17px/1.15 var(--mono);letter-spacing:-.3px}#dz-root .cz-c b small{font-size:10px;font-weight:400}
  #dz-root .cz-c span{font-size:10.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
  #dz-root .cz-c:hover{border-color:var(--line2)}#dz-root .cz-c.on{border-color:var(--text);box-shadow:inset 0 0 0 1px var(--text)}
  #dz-root .cz-c.thin{border:1px dashed var(--line2);opacity:.75}#dz-root .cz-c em{position:absolute;top:2px;right:4px;font-size:9px;font-style:normal;opacity:.8}
  #dz-root .cz-c.empty{background:transparent;border:1px dashed var(--line);color:var(--muted);cursor:default}
  #dz-root .cz-foot{margin-top:10px}
  @media (max-width:640px){#dz-root .cz-grid{grid-template-columns:62px repeat(4,minmax(0,1fr));gap:3px}#dz-root .cz-c b{font-size:14px}#dz-root .cz-c span{font-size:9px}#dz-root .cz-rl b{font-size:11px}#dz-root .cz-h{font-size:10px}}`;
  const st = document.createElement("style");
  st.id = "bond-decision-css";
  st.textContent = css;
  document.head.appendChild(st);

  window.BondDecision = { mount, _govAt: govAt, _buildCurves: buildCurves, _rows: B => (prep(B), ROWS) };
})();
