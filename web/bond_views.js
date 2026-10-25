/* bond_views.js — secondary chart views on the Bonds & Credit Curve tab (lane w1-bonds-nation, 2026-10-23).
   Owner rule (2026-10-23): the best view stays PRIMARY and unchanged; other views are one-click chips, one line of chrome,
   the reader's choice remembered per chart. Built on CVW (chart_views.js) + S3D (surface3d.js) — byte-identical copies of the
   Cockpit's files made by sp500-dashboard/pipeline/sync_cvw.sh; never edit those copies here.
   ONE global: BondViews. app.js (an ES module) calls it at two points and draws its own primary when a call returns false:
     BondViews.curveTab({tsy, tsyDraw, curve, rows, bench}) → true when it mounted the Treasury chart (inventory #5) and
         the government-curves table (#4). tsyDraw(box) = app.js's own scatter of today's curve (the primary, unchanged).
     BondViews.cal(box, {html, cal, buckets, eu, spLabel, codes}) → true when it mounted the rating × maturity table (#9);
         html = app.js's table (the primary, unchanged).
   Views offered (only those that add information):
     #5 Treasury    Today (primary) · Curves (the curve on 7 dates) · Heat map (week × maturity) · 3D (both axes ordered)
     #4 Governments Table (primary) · Curves (one per government) · Heat map (government × maturity, bills included).
        No 3D: the rows are unrelated governments, so a surface between them would invent values that do not exist.
     #9 Ratings     Table (primary) · Curves (one credit curve per letter grade, bp) · Heat map (log colour) · 3D (notch and
        maturity are both ordered; log height with round 10/20/50/100… bp ticks). Needs 2+ buckets and 3+ notches,
        else the table stays alone.
   Ship switch: nothing mounts unless CVW's switch is on (localhost always; the public site when PUBLIC_ON flips).
   Data: curve.json (already loaded) + web/data/curve_hist.json (pipeline/curve_hist.py: weekly TVC:US01Y…30Y since 2016,
   yield_guard-clean), fetched only when the Curve tab is drawn with the switch on. */
(function () {
  'use strict';
  if (window.BondViews) return;
  const fin = v => typeof v === 'number' && isFinite(v);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const dLong = s => { const [y, m, d] = String(s).split('-').map(Number); return `${d} ${MON[m - 1]} ${y}`; };
  const dMon = s => { const [y, m] = String(s).split('-').map(Number); return `${MON[m - 1]} ${y}`; };
  const pct = v => (fin(v) ? v.toFixed(2) + '%' : '—');
  const bp = v => (fin(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(Math.round(v)) + ' bp' : '—');
  const tenL = v => (v < 1 ? Math.round(v * 12) + 'M' : (Math.round(v * 100) / 100) + 'Y');

  /* the ship switch: CVW.live() when it answers true/false; while chart_views.js's `live` key is shadowed by the
     renderer counter (it returns a number), read the same switch it would: PUBLIC_ON or a localhost page. */
  function gate() {
    const C = window.CVW;
    if (!C || typeof C.mount !== 'function') return false;
    const v = typeof C.live === 'function' ? C.live() : false;
    if (v === true || v === false) return v;
    return C.PUBLIC_ON === true || /^(127\.0\.0\.1|localhost)$/.test(location.hostname);
  }
  /* a secondary view = a plot plus one plain-English line under it */
  function shell(box, note) {
    box.innerHTML = `<div class="bv-plot"></div>${note ? `<p class="bv-note">${note}</p>` : ''}`;
    return box.querySelector('.bv-plot');
  }
  const safe = (label, f) => { try { return f(); } catch (e) { console.error('BondViews · ' + label, e); return false; } };

  /* ═══ #5 Treasury curve through time ═══ */
  let HP = null;
  function loadHist() {
    if (!HP) HP = fetch('data/curve_hist.json').then(r => (r.ok ? r.json() : null)).catch(() => null).then(prepHist);
    return HP;
  }
  const decYear = s => { const [y, m, d] = String(s).split('-').map(Number); const t0 = Date.UTC(y, 0, 1), t1 = Date.UTC(y + 1, 0, 1); return y + (Date.UTC(y, m - 1, d) - t0) / (t1 - t0); };
  function prepHist(j) {
    if (!j || !Array.isArray(j.weeks) || !j.weeks.length || !Array.isArray(j.y)) return null;
    const ten = j.tenors.map(Number), W = j.weeks, n = W.length;
    const x = W.map(decYear), byX = new Map(x.map((v, i) => [v, i]));
    const z = ten.map((_, it) => W.map((__, iw) => { const v = j.y[iw] && j.y[iw][it]; return fin(v) ? v : null; }));
    const at = (iw, t) => { const it = ten.indexOf(t); return it < 0 ? null : z[it][iw]; };
    const slope = iw => { const a = at(iw, 2), b = at(iw, 10); return fin(a) && fin(b) ? (b - a) * 100 : null; };
    // chosen dates: now, 3 months, 1, 2 and 5 years ago, the first week, and the most inverted week (10Y − 2Y).
    // Names say "yrs ago", never "5Y", which on this chart already means a 5-year maturity.
    const back = (k, name) => ({ i: Math.max(0, n - 1 - k), name });
    const pick = [back(0, 'now'), back(13, '3 mo ago'), back(52, '1 yr ago'), back(104, '2 yrs ago'), back(261, '5 yrs ago'), { i: 0, name: dMon(W[0]) + ' (first)' }];
    let worst = -1, ws = Infinity;
    W.forEach((_, i) => { const s = slope(i); if (fin(s) && s < ws) { ws = s; worst = i; } });
    if (worst >= 0 && ws < -10 && !pick.some(p => Math.abs(p.i - worst) < 9)) pick.push({ i: worst, name: dMon(W[worst]) + ' (most inverted)' });
    const seen = new Set(), chosen = pick.filter(p => (seen.has(p.i) ? false : seen.add(p.i))).sort((a, b) => a.i - b.i);
    // longest inverted run (10Y below 2Y), for the heat-map line
    let run = null, cur = null;
    W.forEach((_, i) => {
      const s = slope(i);
      if (fin(s) && s < 0) { cur = cur ? { a: cur.a, b: i } : { a: i, b: i }; if (!run || cur.b - cur.a > run.b - run.a) run = cur; } else cur = null;
    });
    return { j, ten, W, n, x, byX, z, at, slope, chosen, worst, ws, run };
  }
  function tsyGrid(H) {
    return {
      x: H.x, y: H.ten, z: H.z, xLabel: 'date', yLabel: 'tenor', zLabel: 'yield, %',
      xFmt: v => String(Math.round(v)), yFmt: tenL, zFmt: v => v.toFixed(2) + '%',
    };
  }
  const weekOf = (H, x) => { const i = H.byX.get(x); return i == null ? H.x.reduce((b, v, k) => (Math.abs(v - x) < Math.abs(H.x[b] - x) ? k : b), 0) : i; };
  const yearTicks = (H, every) => { const out = []; for (let y = Math.ceil(H.x[0]); y <= H.x[H.n - 1]; y += every) out.push(y); return out; };
  function tsyNote(H, key) {
    const now = H.n - 1, s0 = H.slope(now), y2 = H.at(now, 2), y10 = H.at(now, 10);
    const today = fin(s0) ? `Now (${dLong(H.W[now])}) the 2Y pays ${pct(y2)} and the 10Y ${pct(y10)}: ${bp(s0)} of slope (10Y − 2Y).` : '';
    if (key === 'curves') {
      const inv = H.worst >= 0 && H.ws < 0 ? ` At the most inverted week (${dLong(H.W[H.worst])}) the 2Y paid ${bp(-H.ws).replace('+', '')} more than the 10Y — lenders were paid more to lend short.` : '';
      return `Each line is the whole Treasury curve on one date (weekly closes from TradingView, ${dMon(H.W[0])} on). ${today}${inv}`;
    }
    if (key === 'heat') {
      const r = H.run && H.run.b - H.run.a >= 4 ? ` The inverted stretch — the 2Y above the 10Y — ran ${dMon(H.W[H.run.a])} to ${dMon(H.W[H.run.b])}: there the short rows are brighter than the long ones.` : '';
      return `Columns are weeks, rows are maturities; brighter = higher yield.${r} Hover a cell for the week and the 10Y − 2Y slope.`;
    }
    return `Weeks × maturities as a surface; height and colour = yield. Drag to rotate, double-click to reset; exact values are in Heat map. ${today}`;
  }
  function tsyTip(H, xv, t, v) {
    const iw = weekOf(H, xv), s = H.slope(iw), now = H.at(H.n - 1, t);
    return `<b>${esc(dLong(H.W[iw]))}</b><br>${esc(tenL(t))} yield: <b>${esc(pct(v))}</b>` +
      (fin(now) && iw !== H.n - 1 ? `<br>vs now: ${esc(bp((now - v) * 100))}` : '') + (fin(s) ? `<br>10Y − 2Y: ${esc(bp(s))}` : '');
  }
  /* a view whose data arrives later: draw a placeholder, then the real view; the handle forwards to it */
  function later(box, build) {
    let h = null, dead = false;
    box.innerHTML = '<p class="cvw-empty">Loading the weekly history…</p>';
    loadHist().then(H => {
      if (dead) return;
      if (!H) { box.innerHTML = '<p class="cvw-empty">The weekly Treasury history is not built yet (pipeline/curve_hist.py).</p>'; return; }
      try { h = build(H) || null; } catch (e) { console.error('BondViews · treasury', e); box.innerHTML = '<p class="cvw-empty">This view could not be drawn.</p>'; }
    });
    return {
      redraw() { if (h && h.redraw) h.redraw(); },
      destroy() { dead = true; if (h && h.destroy) h.destroy(); },
      camera() { return h && typeof h.camera === 'function' ? h.camera() : undefined; },
    };
  }
  function tsyViews(el, tsyDraw) {
    loadHist();
    const curves = box => later(box, H => window.CVW.curves(shell(box, tsyNote(H, 'curves')), tsyGrid(H), {
      by: 'col', lines: H.chosen.map(c => H.x[c.i]), hScale: 'sqrt', hTicks: H.ten, hFmt: tenL, height: 260, labels: false,
      lineName: v => { const c = H.chosen.find(q => H.x[q.i] === v); return c ? c.name : dLong(H.W[weekOf(H, v)]); },
      tip: d => `${esc((H.chosen.find(q => H.x[q.i] === d.x) || {}).name || '')}<br>` + tsyTip(H, d.x, d.y, d.z),
    }));
    const heat = box => later(box, H => window.CVW.heat(shell(box, tsyNote(H, 'heat')), tsyGrid(H), {
      numbers: false, rowHeight: 26, xTicks: yearTicks(H, 1), tip: d => tsyTip(H, d.x, d.y, d.z),
    }));
    const s3d = (box, ctx) => later(box, H => window.CVW.surface(shell(box, tsyNote(H, '3d')), tsyGrid(H), {
      camera: ctx.camera, mesh: false, yScale: 'sqrt', xTicks: yearTicks(H, 2), yTicks: [1, 2, 5, 10, 20, 30],
      zFmt: v => v.toFixed(1) + '%', tip: d => tsyTip(H, d.x, d.y, d.z),
    }));
    return window.CVW.mount(el, {
      id: 'bonds.tsy', primary: 'today',
      views: [
        { key: 'today', label: 'Today', tip: "today's curve, 1 month to 30 years", draw: box => { tsyDraw(box); } },
        { key: 'curves', label: 'Curves', tip: 'the curve on chosen dates since 2016', draw: curves },
        { key: 'heat', label: 'Heat map', tip: 'every week since 2016 × maturity, coloured by yield', draw: heat },
        { key: '3d', label: '3D', tip: 'weeks × maturities as a surface — drag to rotate', draw: s3d },
      ].filter(v => v.key !== '3d' || (window.S3D && window.S3D.surface)),
    });
  }

  /* ═══ #4 Government curves by currency ═══ */
  const GOV_TEN = [[1 / 12, '01MY'], [0.25, '03MY'], [0.5, '06MY'], [1, '01Y'], [2, '02Y'], [3, '03Y'], [5, '05Y'], [7, '07Y'], [10, '10Y'], [20, '20Y'], [30, '30Y']];
  function govGrid(curve, rows) {
    const tr = curve.treasury || {}, cv = curve.curves || {};
    const val = (cc, suf) => { const v = cc === 'US' ? (tr['US' + suf] || {}).y : cv[cc + suf]; return fin(v) ? v : null; };
    let R = (rows || []).map(([cc, , name, ccy]) => ({ cc, name, ccy, z: GOV_TEN.map(([, suf]) => val(cc, suf)) }))
      .filter(r => r.z.filter(fin).length >= 3);
    const i10 = GOV_TEN.findIndex(t => t[0] === 10);
    R = R.sort((a, b) => (fin(b.z[i10]) ? b.z[i10] : -1e9) - (fin(a.z[i10]) ? a.z[i10] : -1e9));   // highest 10Y first
    return {
      R, i10,
      grid: {
        x: GOV_TEN.map(t => t[0]), y: R.map((_, i) => i), z: R.map(r => r.z), xLabel: 'maturity', yLabel: 'government',
        zLabel: 'yield, %', xFmt: tenL, yFmt: i => (R[i] ? `${R[i].cc} ${R[i].ccy}` : ''), zFmt: v => v.toFixed(2) + '%',
      },
    };
  }
  function govNote(G, key) {
    const R = G.R, hi = R[0], lo = R[R.length - 1], i10 = G.i10;
    const gap = hi && lo && fin(hi.z[i10]) && fin(lo.z[i10]) ? ` ${hi.name} pay ${pct(hi.z[i10])} for 10 years and ${lo.name} ${pct(lo.z[i10])}: ${bp((hi.z[i10] - lo.z[i10]) * 100).replace('+', '')} apart for the same 10-year loan in another currency.` : '';
    if (key === 'curves') return `One line per government, 1 month to 30 years (TradingView benchmarks; gaps = no benchmark at that maturity).${gap}`;
    return `Rows sorted by 10-year yield, highest first; brighter = higher. A row that brightens to the right is a normal, upward-sloping curve; blank = no benchmark.${gap}`;
  }
  function govTip(G, d) {
    const r = G.R[Math.round(d.y)]; if (!r) return '';
    const v10 = r.z[G.i10];
    return `<b>${esc(r.name)}</b> <span style="opacity:.7">${esc(r.ccy)}</span><br>${esc(tenL(d.x))}: <b>${esc(pct(d.z))}</b>` +
      (fin(v10) && d.x !== 10 ? `<br>vs its 10Y: ${esc(bp((d.z - v10) * 100))}` : '');
  }
  function govViews(bench, curve, rows) {
    const wrap = bench.closest('.wrap') || bench;
    const G = govGrid(curve, rows);
    if (G.R.length < 2) return null;
    const host = document.createElement('div'); host.className = 'bv-gov';
    wrap.parentNode.insertBefore(host, wrap);
    wrap.remove();
    const lineNames = v => (G.R[Math.round(v)] ? `${G.R[Math.round(v)].cc} ${G.R[Math.round(v)].name}` : '');
    return window.CVW.mount(host, {
      id: 'bonds.gov', primary: 'table',
      views: [
        { key: 'table', label: 'Table', tip: '2Y · 5Y · 10Y · 30Y benchmarks', draw: box => { box.appendChild(wrap); } },
        { key: 'curves', label: 'Curves', tip: 'one curve per government', draw: box => window.CVW.curves(shell(box, govNote(G, 'curves')), G.grid, {
          hScale: 'sqrt', hTicks: [0.25, 1, 2, 5, 10, 20, 30], hFmt: tenL, height: 250, labels: false, lineName: lineNames, tip: d => govTip(G, d) }) },
        { key: 'heat', label: 'Heat map', tip: 'government × maturity, coloured by yield', draw: box => window.CVW.heat(shell(box, govNote(G, 'heat')), G.grid, {
          rowHeight: 22, tip: d => govTip(G, d) }) },
      ],
    });
  }

  function curveTab(ctx) {
    if (!ctx || !gate()) return false;
    let took = false;
    if (ctx.tsy && typeof ctx.tsyDraw === 'function') took = !!safe('treasury', () => tsyViews(ctx.tsy, ctx.tsyDraw));
    if (ctx.bench && ctx.curve) safe('government curves', () => govViews(ctx.bench, ctx.curve, ctx.rows));
    return took;
  }

  /* ═══ #9 What each rating trades at: rating × maturity bucket → median g-spread ═══ */
  const bucketMid = b => { const m = String(b).match(/(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)/); return m ? (+m[1] + +m[2]) / 2 : null; };
  const lg = v => Math.log10(Math.max(1, v));
  const bpOf = l => Math.round(Math.pow(10, l));
  function calModel(c) {
    const B = (c.buckets || []).filter(b => c.cal && c.cal[b] && fin(bucketMid(b)));
    const codes = (c.codes || []).filter(k => k >= 580 && B.some(b => c.cal[b][String(k)] && fin(c.cal[b][String(k)].median)));
    if (B.length < 2 || codes.length < 3) return null;
    const lab = k => (c.spLabel ? c.spLabel(k) : String(k));
    const cell = (k, b) => c.cal[b][String(k)] || null;
    const z = codes.map(k => B.map(b => { const x = cell(k, b); return x && fin(x.median) && x.median > 0 ? lg(x.median) : null; }));
    const flat = codes.map((k, i) => (/^[A-Z]+$/.test(lab(k)) ? i : -1)).filter(i => i >= 0);
    // 3D height is log10(bp); its ticks sit on round spreads (10, 20, 50, 100 … bp), not on 10^1.5 = 32 bp
    const zs = [].concat(...z).filter(fin), zTicks = [5, 10, 20, 50, 100, 200, 500, 1000, 2000]
      .map(lg).filter(l => zs.length && l >= Math.min(...zs) - 0.05 && l <= Math.max(...zs) + 0.05);
    const grid = {
      x: B.map(bucketMid), y: codes.map((_, i) => i), z, xLabel: 'years to maturity', yLabel: 'official rating',
      zLabel: 'median spread, bp (log scale)', xFmt: v => (B[B.map(bucketMid).indexOf(v)] || tenL(v)), yFmt: i => lab(codes[i]) || '', zFmt: l => bpOf(l) + ' bp',
    };
    // Curves read plain basis points (a straight bp axis): a reader compares the lines' levels and slopes in bp
    const gridBp = Object.assign({}, grid, { z: z.map(r => r.map(l => (fin(l) ? Math.pow(10, l) : null))), zLabel: 'median spread, bp', zFmt: v => Math.round(v) + ' bp' });
    return { B, codes, lab, cell, flat, grid, gridBp, zTicks };
  }
  function calTip(M, d) {
    const ix = M.grid.x.indexOf(d.x), iy = Math.round(d.y), k = M.codes[iy], b = M.B[ix]; if (k == null || b == null) return '';
    const x = M.cell(k, b) || {};
    return `<b>${esc(M.lab(k))}</b> · ${esc(b)}<br>median <b>${esc(fin(x.median) ? Math.round(x.median) + ' bp' : '—')}</b>` +
      (fin(x.p25) && fin(x.p75) ? `<br>middle half ${Math.round(x.p25)}–${Math.round(x.p75)} bp` : '') + (fin(x.n) ? `<br>${x.n} bonds` : '');
  }
  function calNote(M, key, eu) {
    const by = name => M.codes.findIndex(k => M.lab(k) === name);
    const ex = ['BBB', 'BB', 'B', 'A'].map(by).filter(i => i >= 0).map(i => {
      const r = M.grid.z[i], a = r.findIndex(fin), b = r.length - 1 - [...r].reverse().findIndex(fin);
      return a >= 0 && b > a ? { i, a, b, lo: bpOf(r[a]), hi: bpOf(r[b]) } : null;
    }).find(Boolean);
    const worked = ex ? ` Example: ${M.lab(M.codes[ex.i])} pays ${ex.lo} bp at ${M.B[ex.a]} and ${ex.hi} bp at ${M.B[ex.b]} — ${ex.hi - ex.lo >= 0 ? '+' : '−'}${Math.abs(ex.hi - ex.lo)} bp for lending longer.` : '';
    const over = eu ? "over each bond's own government curve" : 'over Treasuries';
    if (key === 'curves') return `A credit curve per letter grade (AAA, AA, A, BBB, BB, B; the +/− notches are in Heat map): median g-spread ${over} by years to maturity. Lower grades sit higher; a steeper line = more extra pay for lending longer.${worked}`;
    if (key === 'heat') return `Every notch × maturity bucket; brighter = wider spread (log colour scale). Spreads widen down the rows (riskier) and mostly to the right (longer).${worked}`;
    return `Rating × maturity as a surface; height and colour = median spread on a log scale (each tick is a round bp level, so 50→100 bp rises as much as 100→200 bp). Drag to rotate; exact values are in Heat map.`;
  }
  function cal(box, c) {
    if (!box || !c || !gate()) return false;
    return !!safe('rating table', () => {
      const M = calModel(c);
      if (!M) return false;
      const lines = M.flat.length >= 3 ? M.flat : null;
      const m = window.CVW.mount(box, {
        id: 'bonds.cal', primary: 'table',
        views: [
          { key: 'table', label: 'Table', tip: 'median g-spread by notch and maturity bucket', draw: b => { b.innerHTML = c.html; } },
          { key: 'curves', label: 'Curves', tip: 'one credit curve per letter grade', draw: b => window.CVW.curves(shell(b, calNote(M, 'curves', c.eu)), M.gridBp, {
            lines, hScale: 'sqrt', hTicks: M.grid.x, height: 260, labels: 'auto', lineName: i => M.lab(M.codes[i]), tip: d => calTip(M, d) }) },
          { key: 'heat', label: 'Heat map', tip: 'every notch × maturity bucket', draw: b => window.CVW.heat(shell(b, calNote(M, 'heat', c.eu)), M.grid, {
            rowHeight: 20, tip: d => calTip(M, d) }) },
          { key: '3d', label: '3D', tip: 'rating × maturity as a surface — drag to rotate', draw: (b, ctx) => window.CVW.surface(shell(b, calNote(M, '3d', c.eu)), M.grid, {
            camera: ctx.camera, xTicks: M.grid.x, yTicks: M.flat.length ? M.flat : null, zTicks: M.zTicks.length >= 2 ? M.zTicks : undefined,
            xLabel: 'maturity', zLabel: 'spread, bp (log)', zFmt: l => String(bpOf(l)),   // short: the 3D frame clips long labels at 375 px
            height: 320, tip: d => calTip(M, d) }) },
        ].filter(v => v.key !== '3d' || (window.S3D && window.S3D.surface)),
      });
      return !!m;
    });
  }

  window.BondViews = { curveTab, cal, gate, _loadHist: loadHist, _calModel: calModel, _prepHist: prepHist };   // _* = for tests
})();
