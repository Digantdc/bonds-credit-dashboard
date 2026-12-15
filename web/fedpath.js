/* fedpath.js — the Fed policy path priced by CBOT 30-Day Fed Funds futures, meeting by meeting (BUILD-DEC2, 2026-12-15).
   One global: window.FedPath = { render(el, data, opts), betaAt(data, years) }.
   Used by the bonds Decide tab (decision.js: buckets follow the page's filters) and by the public page /macro/fed-path/
   (pipeline/seo_fedpath.py in sp500-dashboard: buckets from the JSON). Data: web/data/fed_path.json (pipeline/fed_path.py).
   Draws: a verdict line + 4 tiles · the implied path as a step line against today's target range, with the path priced
   1 week / 1 month ago on demand and a crosshair tooltip · per-meeting cut/hold/hike bars (click one for its
   target-range distribution, the FedWatch read) · the price change per bond bucket if yields move with the path, with the
   horizon, pass-through and an extra surprise as controls · a table view. Descriptive only — no orders. */
(function () {
  "use strict";
  if (window.FedPath) return;
  const fin = v => typeof v === "number" && isFinite(v);
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const dd = iso => { const [y, m, d] = iso.split("-").map(Number); return { y, m, d, s: `${d} ${MON[m - 1]}`, my: `${MON[m - 1]} ${y}`, sy: `${MON[m - 1]} ’${String(y).slice(2)}` }; };
  const pc = (p, d = 0) => (fin(p) ? (p * 100).toFixed(d) + "%" : "—");
  const sg = (v, d = 0, u = "") => (!fin(v) ? "—" : (v > 0.0001 ? "+" : v < -0.0001 ? "−" : "±") + Math.abs(v).toFixed(d) + u);
  const ST = {};   // per-mount UI state, keyed by opts.key

  function betaAt(D, yrs) {
    const t = D && D.betas && D.betas.tenors ? D.betas.tenors.filter(x => fin(x[1])) : [];
    if (!t.length || !fin(yrs)) return 1;
    if (yrs <= t[0][0]) return t[0][1];
    for (let i = 1; i < t.length; i++) if (yrs <= t[i][0]) { const [a, ba] = t[i - 1], [b, bb] = t[i]; return ba + (yrs - a) / (b - a) * (bb - ba); }
    return t[t.length - 1][1];
  }

  /* ── the path chart (SVG sized to its box so text stays legible on a phone) ── */
  function pathChart(D, S, W) {
    const M = D.meetings, r0 = D.effr.rate, lo = D.target.lo, hi = D.target.hi, asof = D.meta.as_of;
    const H = W < 520 ? 210 : 240, L = 46, R = 14, T = 16, B = 40;
    const cmp = S.cmp && D.history && D.history[S.cmp];
    /* the compared path at the same meetings, and what it priced for today */
    let cm = null;
    if (cmp) {
      const by = Object.fromEntries(cmp.path.map(p => [p.date, p.rate]));
      const before = cmp.path.filter(p => p.date < asof);
      cm = [before.length ? before[before.length - 1].rate : cmp.effr].concat(M.map(m => (fin(by[m.date]) ? by[m.date] : null)));
    }
    const pts = [r0].concat(M.map(m => m.rate));
    const all = pts.concat([lo, hi]).concat(cm ? cm.filter(fin) : []);
    let y0 = Math.floor((Math.min(...all) - 0.05) * 4) / 4, y1 = Math.ceil((Math.max(...all) + 0.05) * 4) / 4;
    const n = pts.length, X = i => L + (i + 0.5) * (W - L - R) / n, Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
    const cw = (W - L - R) / n;
    let g = "";
    for (let v = y0; v <= y1 + 1e-9; v += 0.25) g += `<line x1="${L}" x2="${W - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" class="fp-g"/><text x="${L - 6}" y="${(Y(v) + 3.5).toFixed(1)}" text-anchor="end">${v.toFixed(2)}%</text>`;
    const band = `<rect x="${L}" width="${W - L - R}" y="${Y(hi).toFixed(1)}" height="${(Y(lo) - Y(hi)).toFixed(1)}" class="fp-band"/><text x="${W - R - 4}" y="${(Y(hi) - 4).toFixed(1)}" text-anchor="end" class="fp-bl">today’s target ${lo.toFixed(2)}–${hi.toFixed(2)}%</text>`;
    const step = (arr, cls) => {
      let d = "", started = false;
      arr.forEach((v, i) => {
        if (!fin(v)) { started = false; return; }
        const xa = X(i) - cw / 2 + (i === 0 ? cw / 2 : 0), xb = X(i) + cw / 2;
        d += (started ? `L${xa.toFixed(1)},${Y(v).toFixed(1)}` : `M${xa.toFixed(1)},${Y(v).toFixed(1)}`) + `L${xb.toFixed(1)},${Y(v).toFixed(1)}`;
        started = true;
      });
      return `<path d="${d}" class="${cls}"/>`;
    };
    const sel = S.sel;
    const hl = sel != null ? `<rect x="${(X(sel + 1) - cw / 2).toFixed(1)}" width="${cw.toFixed(1)}" y="${T}" height="${H - T - B}" class="fp-sel"/>` : "";
    const dots = pts.map((v, i) => `<circle cx="${X(i).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="${i === sel + 1 ? 5.5 : 4}" class="fp-dot${i === 0 ? " now" : ""}"/>`).join("");
    const cdots = cm ? cm.map((v, i) => (fin(v) ? `<circle cx="${X(i).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="3" class="fp-cdot"/>` : "")).join("") : "";
    const every = W < 520 ? 2 : 1;
    const xl = pts.map((_, i) => {
      if (i === 0) return `<text x="${X(0).toFixed(1)}" y="${H - B + 15}" text-anchor="middle">now</text>`;
      const m = dd(M[i - 1].date);
      if ((i - 1) % every && i - 1 !== sel) return "";
      return `<text x="${X(i).toFixed(1)}" y="${H - B + 15}" text-anchor="middle">${m.s}</text>${m.m === 1 || i === 1 ? `<text x="${X(i).toFixed(1)}" y="${H - B + 28}" text-anchor="middle" class="fp-yr">${m.y}</text>` : ""}`;
    }).join("");
    /* direct label on the peak */
    const pk = M.reduce((a, m, i) => (m.rate > M[a].rate ? i : a), 0);
    const pkl = `<text x="${X(pk + 1).toFixed(1)}" y="${(Y(M[pk].rate) - 9).toFixed(1)}" text-anchor="middle" class="fp-pk">${M[pk].rate.toFixed(2)}%</text>`;
    const hits = pts.map((_, i) => `<rect x="${(X(i) - cw / 2).toFixed(1)}" width="${cw.toFixed(1)}" y="${T}" height="${H - T}" class="fp-hit" data-i="${i}"/>`).join("");
    return `<svg class="fp-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Implied federal funds rate after each FOMC meeting">
      ${g}${band}${hl}<line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" class="fp-ax"/>
      ${cm ? step(cm, "fp-cline") : ""}${step(pts, "fp-line")}${cdots}${dots}${pkl}${xl}
      <line class="fp-xh" x1="0" x2="0" y1="${T}" y2="${H - B}" style="display:none"/>${hits}</svg>`;
  }

  function tipHTML(D, S, i) {
    const r0 = D.effr.rate;
    if (i === 0) return `<b>Now</b><br>EFFR ${r0.toFixed(2)}% (${dd(D.effr.date).s})<br>target ${D.target.lo.toFixed(2)}–${D.target.hi.toFixed(2)}%`;
    const m = D.meetings[i - 1], c = S.cmp && D.history && D.history[S.cmp];
    const was = c ? (c.path.find(p => p.date === m.date) || {}).rate : null;
    return `<b>FOMC ${dd(m.date).s} ${dd(m.date).y}</b>${m.sep ? " · projections" : ""}<br>implied ${m.rate.toFixed(3)}% · ${sg(m.move_bp, 0, " bp")} at this meeting<br>` +
      `${sg(m.cum_bp, 0, " bp")} vs today’s EFFR${fin(was) ? `<br>${S.cmp === "1w" ? "1 week" : "1 month"} ago: ${was.toFixed(3)}% (${sg((m.rate - was) * 100, 0, " bp")})` : ""}` +
      `<br>cut ${pc(m.p_cut)} · hold ${pc(m.p_hold)} · hike ${pc(m.p_hike)}`;
  }

  /* ── per-meeting bars: this meeting's own cut / hold / hike odds ── */
  function meetBars(D, S) {
    return `<div class="fp-mb" style="grid-template-columns:repeat(${D.meetings.length},minmax(0,1fr))">` + D.meetings.map((m, i) => {
      const seg = (p, cls, lab) => (p > 0.004 ? `<i class="${cls}" style="flex:${p.toFixed(4)}" title="${lab} ${pc(p)}"></i>` : "");
      const lead = m.p_hike >= m.p_cut ? (m.p_hike >= 0.05 ? `${pc(m.p_hike)}<span>↑</span>` : `${pc(m.p_hold)}<span>=</span>`) : `${pc(m.p_cut)}<span>↓</span>`;
      const dm = dd(m.date);
      return `<button class="fp-m${S.sel === i ? " on" : ""}" data-m="${i}" aria-label="FOMC ${dm.s} ${dm.y}: cut ${pc(m.p_cut)}, hold ${pc(m.p_hold)}, hike ${pc(m.p_hike)}">
        <span class="fp-stk">${seg(m.p_hike, "hk", "hike")}${seg(m.p_hold, "hd", "hold")}${seg(m.p_cut, "ct", "cut")}</span>
        <span class="fp-ml">${lead}</span><span class="fp-md">${dm.s}</span><span class="fp-my">${dm.sy}</span></button>`;
    }).join("") + `</div>`;
  }

  function dist(D, S) {
    const m = D.meetings[S.sel];
    if (!m) return "";
    const cur = `${D.target.lo.toFixed(2)}–${D.target.hi.toFixed(2)}`, mx = Math.max(...m.dist.map(x => x.p));
    const rows = m.dist.slice().sort((a, b) => b.steps - a.steps).map(x => `<div class="fp-dr${x.range === cur ? " cur" : ""}"><span class="fp-dl">${x.range}%${x.range === cur ? " <small>today</small>" : ""}</span>
      <span class="fp-dt"><i style="width:${(x.p / mx * 100).toFixed(1)}%" class="${x.steps > 0 ? "hk" : x.steps < 0 ? "ct" : "hd"}"></i></span><b>${pc(x.p, x.p < 0.1 ? 1 : 0)}</b></div>`).join("");
    const own = m.own.map(o => `${o.bp === 0 ? "hold" : o.bp > 0 ? `hike ${o.bp} bp` : `cut ${-o.bp} bp`} <b>${pc(o.p)}</b>`).join(" · ");
    const dm = dd(m.date);
    return `<div class="fp-dist"><div class="fp-dh"><b>After the ${dm.s} ${dm.y} meeting</b>${m.sep ? ' <span class="fp-tag">with projections</span>' : ""}
      <span class="fp-dim">target-range odds, all meetings to then compounded · this meeting alone: ${own}</span></div>${rows}</div>`;
  }

  /* ── bucket impact ── */
  function impactBody(D, S, buckets) {
    const M = D.meetings, h = M[S.hz], r0 = D.effr.rate;
    const pol = (h.rate - r0) * 100 + S.sur;
    const rows = buckets.map(b => {
      const beta = S.pt === "beta" ? (fin(b.beta) ? b.beta : betaAt(D, b.years)) : 1;
      const dy = pol * beta, hit = -b.dur * dy / 100;
      return { b, beta, dy, hit };
    });
    const mx = Math.max(0.5, ...rows.map(r => Math.abs(r.hit)));
    const groups = [...new Set(rows.map(r => r.b.group || ""))];
    const body = groups.map(gp => (gp ? `<div class="fp-bg">${esc(gp)}</div>` : "") + rows.filter(r => (r.b.group || "") === gp).map(r => {
      const w = Math.abs(r.hit) / mx * 50;
      return `<div class="fp-br" title="${esc(r.b.label)}: modified duration ${r.b.dur.toFixed(2)} × yield change ${sg(r.dy, 0, " bp")}${S.pt === "beta" ? ` (pass-through ${r.beta.toFixed(2)})` : ""}">
        <span class="fp-bl2"><b>${esc(r.b.label)}</b><small>${fin(r.b.n) ? r.b.n.toLocaleString("en-US") + " bonds · " : ""}mod dur ${r.b.dur.toFixed(1)}${S.pt === "beta" ? ` · β ${r.beta.toFixed(2)}` : ""}</small></span>
        <span class="fp-bt"><span class="fp-b0"></span><i class="${r.hit < 0 ? "neg" : "pos"}" style="${r.hit < 0 ? `right:50%` : `left:50%`};width:${w.toFixed(1)}%"></i></span>
        <b class="fp-bv">${sg(r.hit, 1, "%")}</b></div>`;
    }).join("")).join("");
    const lead = `If yields move with the policy path to <b>${dd(h.date).my}</b> — <b>${sg((h.rate - r0) * 100, 0, " bp")}</b> priced${S.sur ? `, <b>${sg(S.sur, 0, " bp")}</b> surprise on top` : ""}${S.pt === "beta" ? ", scaled by each tenor’s measured pass-through" : ", one for one"} — prices change by:`;
    return `<p class="fp-lead">${lead}</p><div class="fp-bars">${body}</div>`;
  }
  function impact(D, S, buckets) {
    const M = D.meetings;
    const opts = M.map((m, i) => `<option value="${i}"${i === S.hz ? " selected" : ""}>${dd(m.date).s} ${dd(m.date).y} (${sg(m.cum_bp, 0, " bp")})</option>`).join("");
    return `<div class="fp-ctl fp-ictl"><label>path to <select data-fp="hz">${opts}</select></label>
      <span class="fp-chips" role="group" aria-label="pass-through"><button data-pt="par" class="${S.pt === "par" ? "on" : ""}" title="every bucket's yield moves by the full policy change">1 : 1</button><button data-pt="beta" class="${S.pt === "beta" ? "on" : ""}" title="${esc(D.betas ? D.betas.how + ", " + D.betas.window : "")}">measured pass-through</button></span>
      <label class="fp-sur">surprise <input type="range" min="-100" max="100" step="25" value="${S.sur}" data-fp="sur" aria-label="extra policy move beyond the priced path, bp"><b class="fp-surv">${sg(S.sur, 0, " bp")}</b></label></div>
      <div class="fp-ib">${impactBody(D, S, buckets)}</div>
      <p class="fp-dim fp-note">Price change ≈ − modified duration × yield change (convexity left out, so large moves overstate losses slightly). Today’s yields already include the priced path: the bars show what is at stake if it were <i>not</i> priced — or what a surprise of that size would do. Measured pass-through: ${D.betas ? esc(D.betas.how) + " (" + esc(D.betas.window) + ")" : "not available"}; the 30-year has moved about ${D.betas ? (betaAt(D, 30) * 100).toFixed(0) : "—"} bp per 100 bp at the 1-year.</p>`;
  }

  function table(D) {
    const M = D.meetings, cur = `${D.target.lo.toFixed(2)}–${D.target.hi.toFixed(2)}`;
    const rows = M.map(m => {
      const top = m.dist.reduce((a, x) => (x.p > a.p ? x : a), m.dist[0]);
      return `<tr><td>${dd(m.date).s} ${dd(m.date).y}${m.sep ? "*" : ""}</td><td>${m.rate.toFixed(3)}%</td><td>${sg(m.move_bp, 1)}</td><td>${sg(m.cum_bp, 1)}</td><td>${pc(m.p_cut)}</td><td>${pc(m.p_hold)}</td><td>${pc(m.p_hike)}</td><td>${top.range}% (${pc(top.p)})${top.range === cur ? " = today" : ""}</td></tr>`;
    }).join("");
    const cs = D.contracts.map(c => `<tr><td>${esc(c.sym.replace("CBOT:", ""))}</td><td>${c.month}</td><td>${c.price.toFixed(4)}</td><td>${c.implied.toFixed(3)}%</td><td>${(c.oi || 0).toLocaleString("en-US")}${c.thin ? " (thin)" : ""}</td><td>${fin(c.fit_bp) ? sg(c.fit_bp, 1) : "—"}</td></tr>`).join("");
    return `<details class="fp-tbl"><summary>Table view · meetings and contracts</summary><div class="fp-tw"><table><thead><tr><th>FOMC decision</th><th>Implied rate after</th><th>Move bp</th><th>vs EFFR bp</th><th>Cut</th><th>Hold</th><th>Hike</th><th>Most likely target</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="fp-dim">* meeting with a Summary of Economic Projections. Move and odds at each meeting are relative to the rate priced just before it.</p>
      <div class="fp-tw"><table><thead><tr><th>Contract</th><th>Month</th><th>Price</th><th>Implied avg</th><th>Open interest</th><th>Fit residual bp</th></tr></thead><tbody>${cs}</tbody></table></div></details>`;
  }

  function render(el, D, opts) {
    opts = opts || {};
    if (!el) return;
    if (!D || !D.meetings || !D.meetings.length) { el.innerHTML = '<p class="fp-dim">Rate path not available (web/data/fed_path.json missing — run pipeline/fed_path.py).</p>'; return; }
    const key = opts.key || "main";
    const pk = D.meetings.reduce((a, m, i) => (m.rate > D.meetings[a].rate ? i : a), 0);
    const S = ST[key] || (ST[key] = { cmp: "", sel: 0, hz: pk, pt: "par", sur: 0 });
    if (S.sel >= D.meetings.length) S.sel = 0;
    if (S.hz >= D.meetings.length) S.hz = pk;
    const buckets = (opts.buckets && opts.buckets.length ? opts.buckets : D.buckets) || [];
    const t = D.target, m0 = D.meetings[0], peak = D.peak;
    const W = Math.max(300, Math.min(1320, (el.clientWidth || 720) - 2));
    const since = t.since ? `${fin(t.prev_hi) ? sg((t.hi - t.prev_hi) * 100, 0, " bp") + " on " : "since "}${dd(t.since).s} ${dd(t.since).y}` : "";
    const lean = m0.p_hike >= m0.p_cut ? ["hike", m0.p_hike] : ["cut", m0.p_cut];
    const asof = dd(D.meta.as_of);
    el.innerHTML = `<div class="fp">
      ${opts.noHead ? "" : `<p class="fp-h">${esc(D.headline)}</p>`}
      <div class="fp-tiles">
        <div class="fp-tile"><small>Fed target range</small><b>${t.lo.toFixed(2)}–${t.hi.toFixed(2)}%</b><span>${esc(since)}</span></div>
        <div class="fp-tile"><small>Effective fed funds</small><b>${D.effr.rate.toFixed(2)}%</b><span>${dd(D.effr.date).s} fixing</span></div>
        <div class="fp-tile"><small>Priced to the peak</small><b>${sg(peak.cum_bp, 0, " bp")}</b><span>${peak.rate.toFixed(2)}% by ${dd(peak.date).my}</span></div>
        <div class="fp-tile"><small>Next meeting · ${dd(m0.date).s}</small><b>${pc(lean[1])} ${lean[1] >= 0.05 ? lean[0] : "hold"}</b><span>hold ${pc(m0.p_hold)}</span></div>
      </div>
      <div class="fp-ctl"><span class="fp-leg"><i class="k-line"></i>implied rate after each meeting</span>${S.cmp ? `<span class="fp-leg"><i class="k-cline"></i>priced ${S.cmp === "1w" ? "1 week" : "1 month"} ago</span>` : ""}
        <span class="fp-chips" role="group" aria-label="compare with"><button data-cmp="" class="${!S.cmp ? "on" : ""}">today</button><button data-cmp="1w" class="${S.cmp === "1w" ? "on" : ""}" ${D.history && D.history["1w"] ? "" : "disabled"}>vs 1 week ago</button><button data-cmp="1m" class="${S.cmp === "1m" ? "on" : ""}" ${D.history && D.history["1m"] ? "" : "disabled"}>vs 1 month ago</button></span></div>
      <div class="fp-chart">${pathChart(D, S, W)}<div class="fp-tip" hidden></div></div>
      <div class="fp-sub"><b>Odds at each meeting</b><span class="fp-leg"><i class="sw hk"></i>hike</span><span class="fp-leg"><i class="sw hd"></i>hold</span><span class="fp-leg"><i class="sw ct"></i>cut</span><span class="fp-dim">click a meeting for its target-range odds</span></div>
      ${meetBars(D, S)}${dist(D, S)}
      ${buckets.length ? `<h4 class="fp-h4">Price hit by bond bucket${opts.bucketNote ? ` <span class="fp-dim">${opts.bucketNote}</span>` : ""}</h4>${impact(D, S, buckets)}` : ""}
      ${opts.noTable ? "" : table(D)}
      <p class="fp-src">Futures as of ${asof.s} ${asof.y} close · implied rate = 100 − price · joint fit across ${D.contracts.length} contracts (worst residual ${D.meta.fit_max_bp} bp) · odds by CME FedWatch’s method · sources: ${D.meta.sources.map(s => `<a href="${esc(s.url)}" rel="noopener" target="_blank">${esc(s.name.split(" (")[0].split(",")[0])}</a>`).join(" · ")}. Descriptive only — not advice.${opts.more || ""}</p>
    </div>`;
    wire(el, D, opts);
  }

  function wire(el, D, opts) {
    const S = ST[opts.key || "main"], again = () => render(el, D, opts);
    el.onclick = e => {
      const b = e.target.closest && e.target.closest("button");
      if (b && el.contains(b)) {
        if (b.dataset.cmp != null) { S.cmp = b.dataset.cmp; return again(); }
        if (b.dataset.m != null) { S.sel = +b.dataset.m; return again(); }
        if (b.dataset.pt) { S.pt = b.dataset.pt; return again(); }
      }
      const h = e.target.closest && e.target.closest("rect.fp-hit");
      if (h && +h.dataset.i > 0) { S.sel = +h.dataset.i - 1; S.hz = S.sel; again(); }
    };
    el.onchange = e => { if (e.target.dataset && e.target.dataset.fp === "hz") { S.hz = +e.target.value; again(); } };
    el.oninput = e => {
      if (e.target.dataset && e.target.dataset.fp === "sur") {
        S.sur = +e.target.value;
        const ib = el.querySelector(".fp-ib"), lab = el.querySelector(".fp-surv");
        if (ib) ib.innerHTML = impactBody(D, S, (opts.buckets && opts.buckets.length ? opts.buckets : D.buckets) || []);
        if (lab) lab.textContent = sg(S.sur, 0, " bp");
      }
    };
    const svg = el.querySelector(".fp-svg"), tip = el.querySelector(".fp-tip"), xh = el.querySelector(".fp-xh");
    if (svg && tip) {
      const show = ev => {
        const h = ev.target.closest && ev.target.closest("rect.fp-hit");
        if (!h) return;
        const i = +h.dataset.i, x = +h.getAttribute("x") + +h.getAttribute("width") / 2;
        xh.setAttribute("x1", x); xh.setAttribute("x2", x); xh.style.display = "";
        tip.innerHTML = tipHTML(D, S, i); tip.hidden = false;
        const box = svg.getBoundingClientRect(), wrap = el.querySelector(".fp-chart").getBoundingClientRect();
        const tw = tip.offsetWidth, left = Math.min(Math.max(4, box.left - wrap.left + x - tw / 2), wrap.width - tw - 4);
        tip.style.left = left + "px"; tip.style.top = "4px";
      };
      svg.addEventListener("mousemove", show);
      svg.addEventListener("touchstart", show, { passive: true });
      svg.addEventListener("mouseleave", () => { tip.hidden = true; xh.style.display = "none"; });
    }
    if (!el._fpResize) {
      let t = null, w0 = el.clientWidth;
      el._fpResize = () => { clearTimeout(t); t = setTimeout(() => { if (el.isConnected && Math.abs(el.clientWidth - w0) > 30) { w0 = el.clientWidth; render(el, el._fpD, el._fpO); } }, 200); };
      window.addEventListener("resize", el._fpResize);
    }
    el._fpD = D; el._fpO = opts;
  }

  const css = `
  .fp{--fp-line:var(--line,var(--border,#dde2ea));--fp-panel2:var(--panel2,var(--thead,#eef1f5));--fp-muted:var(--muted,#57626f);--fp-text:var(--text,#0f141b);
    --fp-acc:var(--accent,#2962ff);--fp-hk:#d9701a;--fp-hd:#a3adb9;--fp-ct:#1f7ed0;--fp-neg:var(--red,var(--bear,#cf2f38));--fp-pos:var(--green,var(--bull,#12916a));
    --fp-mono:var(--mono,ui-monospace,SFMono-Regular,Menlo,monospace);font-size:13px;color:var(--fp-text);min-width:0}
  @media (prefers-color-scheme:dark){.fp{--fp-hk:#f28c3a;--fp-hd:#5b6675;--fp-ct:#39a0ed}}
  :root[data-theme="dark"] .fp{--fp-hk:#f28c3a;--fp-hd:#5b6675;--fp-ct:#39a0ed}
  :root[data-theme="light"] .fp{--fp-hk:#d9701a;--fp-hd:#a3adb9;--fp-ct:#1f7ed0}
  .fp .fp-h{font-size:15px;line-height:1.45;margin:0 0 10px;font-weight:600}
  .fp .fp-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:0 0 10px}
  .fp .fp-tile{border:1px solid var(--fp-line);border-radius:8px;padding:8px 10px;background:var(--fp-panel2);display:flex;flex-direction:column;gap:1px;min-width:0}
  .fp .fp-tile small{font-size:11px;color:var(--fp-muted)}.fp .fp-tile b{font:650 19px/1.2 var(--fp-mono);letter-spacing:-.3px}.fp .fp-tile span{font-size:11px;color:var(--fp-muted)}
  .fp .fp-ctl{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin:6px 0;font-size:12px;color:var(--fp-muted)}
  .fp .fp-chips{display:inline-flex;gap:3px;flex-wrap:wrap}
  .fp .fp-chips button{padding:3px 9px;border:1px solid var(--fp-line);border-radius:999px;background:transparent;color:var(--fp-muted);font-size:11.5px;cursor:pointer}
  .fp .fp-chips button.on{background:var(--fp-acc);border-color:var(--fp-acc);color:#fff}.fp .fp-chips button:disabled{opacity:.4;cursor:default}
  .fp .fp-leg{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;color:var(--fp-muted)}
  .fp .fp-leg i{display:inline-block}.fp .k-line{width:18px;height:2px;background:var(--fp-acc)}.fp .k-cline{width:18px;border-top:2px dashed var(--fp-muted)}
  .fp .sw{width:10px;height:10px;border-radius:2px}.fp .sw.hk{background:var(--fp-hk)}.fp .sw.hd{background:var(--fp-hd)}.fp .sw.ct{background:var(--fp-ct)}
  .fp .fp-chart{position:relative;overflow:hidden}
  .fp .fp-svg{display:block;max-width:100%;height:auto}
  .fp .fp-svg text{font-size:10.5px;fill:var(--fp-muted);font-family:var(--fp-mono)}.fp .fp-svg .fp-yr{font-size:9.5px;opacity:.8}
  .fp .fp-svg .fp-g{stroke:var(--fp-line);stroke-width:1}.fp .fp-svg .fp-ax{stroke:var(--fp-muted);opacity:.5}
  .fp .fp-svg .fp-band{fill:var(--fp-acc);opacity:.08}.fp .fp-svg .fp-bl{font-size:10px}
  .fp .fp-svg .fp-line{fill:none;stroke:var(--fp-acc);stroke-width:2.2;stroke-linejoin:round}
  .fp .fp-svg .fp-cline{fill:none;stroke:var(--fp-muted);stroke-width:1.6;stroke-dasharray:5 4}
  .fp .fp-svg .fp-dot{fill:var(--fp-acc);stroke:var(--panel,#fff);stroke-width:2}.fp .fp-svg .fp-dot.now{fill:var(--panel,#fff);stroke:var(--fp-acc)}
  .fp .fp-svg .fp-cdot{fill:var(--fp-muted)}.fp .fp-svg .fp-pk{fill:var(--fp-text);font-weight:600}
  .fp .fp-svg .fp-sel{fill:var(--fp-acc);opacity:.07}.fp .fp-svg .fp-xh{stroke:var(--fp-muted);stroke-dasharray:2 3}
  .fp .fp-svg .fp-hit{fill:transparent;cursor:pointer}
  .fp .fp-tip{position:absolute;z-index:3;pointer-events:none;background:var(--tip-bg,var(--panel,#fff));border:1px solid var(--fp-line);border-radius:7px;padding:6px 9px;font-size:11.5px;line-height:1.45;box-shadow:0 6px 18px rgba(0,0,0,.14);max-width:240px}
  .fp .fp-sub{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center;margin:10px 0 4px;font-size:12.5px}
  .fp .fp-mb{display:grid;gap:4px}
  .fp .fp-m{display:flex;flex-direction:column;align-items:stretch;gap:2px;padding:4px 2px;border:1px solid transparent;border-radius:7px;background:transparent;color:var(--fp-text);cursor:pointer;font:inherit;min-width:0}
  .fp .fp-m:hover{border-color:var(--fp-line)}.fp .fp-m.on{border-color:var(--fp-acc);background:var(--fp-panel2)}
  .fp .fp-stk{display:flex;flex-direction:column;gap:2px;height:72px}
  .fp .fp-stk i{display:block;min-height:2px}.fp .fp-stk i:first-child{border-radius:4px 4px 0 0}.fp .fp-stk i:last-child{border-radius:0 0 4px 4px}.fp .fp-stk i:only-child{border-radius:4px}
  .fp i.hk{background:var(--fp-hk)}.fp i.hd{background:var(--fp-hd)}.fp i.ct{background:var(--fp-ct)}
  .fp .fp-ml{font:600 11.5px var(--fp-mono);text-align:center;white-space:nowrap}.fp .fp-ml span{color:var(--fp-muted);margin-left:1px}
  .fp .fp-md{font-size:10.5px;text-align:center;color:var(--fp-muted);white-space:nowrap}.fp .fp-my{font-size:9.5px;text-align:center;color:var(--fp-muted);opacity:.8}
  .fp .fp-dist{margin:8px 0 4px;padding:8px 10px;border:1px solid var(--fp-line);border-radius:8px}
  .fp .fp-dh{display:flex;flex-wrap:wrap;gap:3px 10px;align-items:baseline;margin-bottom:6px;font-size:12.5px}
  .fp .fp-tag{font-size:10.5px;border:1px solid var(--fp-line);border-radius:5px;padding:0 5px;color:var(--fp-muted)}
  .fp .fp-dr{display:grid;grid-template-columns:118px 1fr 52px;gap:8px;align-items:center;font-size:12px;padding:1px 0}
  .fp .fp-dr b{font-family:var(--fp-mono);text-align:right}.fp .fp-dr.cur .fp-dl{font-weight:650}.fp .fp-dl small{color:var(--fp-muted);font-weight:400}
  .fp .fp-dt{height:12px;position:relative}.fp .fp-dt i{display:block;height:100%;border-radius:0 4px 4px 0;min-width:2px}
  .fp .fp-h4{margin:16px 0 4px;font-size:13.5px}
  .fp .fp-ictl select{padding:2px 4px;border:1px solid var(--fp-line);border-radius:6px;background:var(--fp-panel2);color:var(--fp-text);max-width:100%}
  .fp .fp-sur{display:inline-flex;align-items:center;gap:6px}.fp .fp-sur input{width:130px;accent-color:var(--fp-acc)}.fp .fp-sur b{font-family:var(--fp-mono);color:var(--fp-text);min-width:52px}
  .fp .fp-lead{margin:6px 0;font-size:12.5px}
  .fp .fp-bg{font-size:11px;color:var(--fp-muted);font-weight:600;margin:6px 0 2px;text-transform:uppercase;letter-spacing:.03em}
  .fp .fp-br{display:grid;grid-template-columns:minmax(0,210px) minmax(60px,1fr) 58px;gap:8px;align-items:center;padding:3px 0;border-bottom:1px solid var(--fp-line)}
  .fp .fp-bl2{display:flex;flex-direction:column;min-width:0}.fp .fp-bl2 b{font-size:12px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fp .fp-bl2 small{font-size:10.5px;color:var(--fp-muted)}
  .fp .fp-bt{position:relative;height:14px}.fp .fp-b0{position:absolute;left:50%;top:-3px;bottom:-3px;border-left:1px solid var(--fp-muted);opacity:.6}
  .fp .fp-bt i{position:absolute;top:0;height:100%;min-width:2px}.fp .fp-bt i.neg{background:var(--fp-neg);border-radius:4px 0 0 4px}.fp .fp-bt i.pos{background:var(--fp-pos);border-radius:0 4px 4px 0}
  .fp .fp-bv{font:650 12.5px var(--fp-mono);text-align:right}
  .fp .fp-dim{color:var(--fp-muted);font-size:11.5px}.fp .fp-note{margin:6px 0 0;line-height:1.5}
  .fp .fp-tbl{margin:10px 0 0;font-size:12px}.fp .fp-tbl summary{cursor:pointer;color:var(--fp-muted)}
  .fp .fp-tw{overflow-x:auto;max-width:100%;margin:6px 0}
  .fp .fp-tw table{border-collapse:collapse;font-size:11.5px;font-variant-numeric:tabular-nums;white-space:nowrap}
  .fp .fp-tw th,.fp .fp-tw td{padding:3px 8px;border-bottom:1px solid var(--fp-line);text-align:right}.fp .fp-tw th:first-child,.fp .fp-tw td:first-child{text-align:left}
  .fp .fp-tw th{color:var(--fp-muted);font-weight:600}
  .fp .fp-src{margin:10px 0 0;font-size:11px;color:var(--fp-muted);line-height:1.5}
  @media (max-width:640px){.fp .fp-tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.fp .fp-br{grid-template-columns:minmax(0,1.3fr) minmax(40px,1fr) 50px}
    .fp .fp-dr{grid-template-columns:96px 1fr 46px}.fp .fp-md{font-size:9.5px}.fp .fp-ml{font-size:10px}.fp .fp-sur input{width:100px}}`;
  const st = document.createElement("style");
  st.id = "fedpath-css";
  st.textContent = css;
  document.head.appendChild(st);

  window.FedPath = { render, betaAt };
})();
