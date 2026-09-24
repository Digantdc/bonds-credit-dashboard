/* charts.js — Bonds & Credit: dependency-free SVG charts.
   Colours are CSS custom properties written as inline styles (style="stroke:var(--blue)"), so a theme
   switch re-paints every chart with no redraw. Each helper takes a container element, clears it, draws
   an <svg viewBox="0 0 W H" width=100%> sized to the container's current width and wires a tooltip. */

const NS = "http://www.w3.org/2000/svg";
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const PAL = {
  blue: "var(--blue)", green: "var(--green)", red: "var(--red)", amber: "var(--amber)", orange: "var(--orange)",
  violet: "var(--violet)", muted: "var(--muted)", dim: "var(--dim)", accent: "var(--accent)",
};

/* ---------------------------------------------------------------- primitives */
function sv(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function text(parent, x, y, s, cls, anchor = "start", attrs = {}) {
  const t = sv("text", { x, y, class: cls, "text-anchor": anchor, ...attrs }, parent);
  t.textContent = s;
  return t;
}
function frame(box, height) {
  box.innerHTML = "";
  box.classList.add("chartbox");
  const W = Math.max(320, Math.round(box.clientWidth || 760));
  const svg = sv("svg", { viewBox: `0 0 ${W} ${height}`, class: "chart", width: "100%" }, box);
  const tip = document.createElement("div");
  tip.className = "ctip";
  box.appendChild(tip);
  return { svg, tip, W, H: height };
}
function empty(svg, W, H, msg) { text(svg, W / 2, H / 2, msg || "no data", "c-empty", "middle"); }
function linScale(d0, d1, r0, r1) {
  const k = (r1 - r0) / ((d1 - d0) || 1);
  const f = v => r0 + (v - d0) * k;
  f.inv = p => d0 + (p - r0) / k;
  return f;
}
function niceTicks(lo, hi, n = 5) {
  const span = (hi - lo) || 1, raw = span / n;
  const mag = Math.pow(10, Math.floor(Math.log10(raw))), norm = raw / mag;
  const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toFixed(10));
  return out;
}
function padDomain(lo, hi, f = 0.06) {
  if (!(hi > lo)) { const d = Math.abs(lo) * 0.05 || 1; return [lo - d, hi + d]; }
  const p = (hi - lo) * f;
  return [lo - p, hi + p];
}
export function fmtNum(v) {
  if (v == null || !Number.isFinite(v)) return "—";
  if (Math.abs(v) >= 1000) return v.toLocaleString("en-US", { maximumFractionDigits: 0 });
  return Number.isInteger(v) ? String(v) : v.toFixed(Math.abs(v) < 10 ? 2 : 1);
}
const row = (color, name, val) => `<div><i style="background:${color}"></i>${name}<span>${val}</span></div>`;
function legend(box, items) {
  if (!items || !items.length) return;
  const lg = document.createElement("div");
  lg.className = "legend";
  lg.innerHTML = items.map(i => `<span><i style="background:${i.hollow ? "transparent" : i.color};border:1.5px solid ${i.color}${i.dash ? ";border-style:dashed" : ""}"></i>${i.name}</span>`).join("");
  box.appendChild(lg);
}
/* Tooltip wiring: `onMove(mx,my)` gets viewBox coordinates and returns tooltip html (or null to hide). */
function wireTip(svg, box, tip, W, onMove, onLeave) {
  svg.addEventListener("mousemove", e => {
    const r = svg.getBoundingClientRect(), k = W / (r.width || W);
    const html = onMove((e.clientX - r.left) * k, (e.clientY - r.top) * k);
    if (!html) { tip.style.display = "none"; return; }
    tip.innerHTML = html;
    tip.style.display = "block";
    const b = box.getBoundingClientRect();
    let x = e.clientX - b.left + 14, y = e.clientY - b.top + 12;
    if (x + tip.offsetWidth > b.width - 2) x = Math.max(0, e.clientX - b.left - tip.offsetWidth - 14);
    if (y + tip.offsetHeight > b.height - 2) y = Math.max(0, y - tip.offsetHeight - 24);
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  });
  svg.addEventListener("mouseleave", () => { tip.style.display = "none"; if (onLeave) onLeave(); });
}

/* ---------------------------------------------------------------- time helpers */
const ts = d => typeof d === "number" ? d : Date.parse(String(d).length === 10 ? d + "T00:00:00Z" : d);
const iso = t => new Date(t).toISOString().slice(0, 10);
function monthTicks(t0, t1, maxN = 8) {
  const d = new Date(t0);
  d.setUTCDate(1); d.setUTCHours(0, 0, 0, 0);
  if (d.getTime() < t0) d.setUTCMonth(d.getUTCMonth() + 1);
  const all = [];
  while (d.getTime() <= t1) { all.push(d.getTime()); d.setUTCMonth(d.getUTCMonth() + 1); }
  const step = Math.max(1, Math.ceil(all.length / maxN));
  return all.filter((_, i) => i % step === 0);
}
const monthLabel = (t, year) => {
  const d = new Date(t);
  return MON[d.getUTCMonth()] + (year || d.getUTCMonth() === 0 ? " " + String(d.getUTCFullYear()).slice(2) : "");
};
/* Month ticks for a ~1y window, January ticks for multi-year rating histories. */
function timeTicks(t0, t1, maxN = 8) {
  const yrs = (t1 - t0) / (365.25 * 864e5);
  if (yrs <= 2.5) return monthTicks(t0, t1, maxN).map((t, i) => ({ t, label: monthLabel(t, i === 0) }));
  const d = new Date(t0);
  d.setUTCMonth(0, 1); d.setUTCHours(0, 0, 0, 0);
  if (d.getTime() < t0) d.setUTCFullYear(d.getUTCFullYear() + 1);
  const all = [];
  while (d.getTime() <= t1) { all.push(d.getTime()); d.setUTCFullYear(d.getUTCFullYear() + 1); }
  const step = Math.max(1, Math.ceil(all.length / maxN));
  return all.filter((_, i) => i % step === 0).map(t => ({ t, label: String(new Date(t).getUTCFullYear()) }));
}
function nearest(pts, t) {
  let lo = 0, hi = pts.length - 1;
  while (lo < hi) { const m = (lo + hi) >> 1; if (pts[m][0] < t) lo = m + 1; else hi = m; }
  const a = pts[lo], b = pts[lo - 1];
  return b && Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a;
}

/* ---------------------------------------------------------------- line chart (time x, dual y)
   series: [{name, pts:[[date, v]…], axis:"l"|"r"|"free", color, width, dash, fmt}]. A "free" series is
   scaled to its own range and drawn faint with no axis (the 10y Treasury behind a price chart). */
export function lineChart(box, o = {}) {
  const H = o.height || 260, { svg, tip, W } = frame(box, H);
  const series = (o.series || []).map(s => ({
    ...s,
    pts: (s.pts || []).filter(p => p && p[1] != null && Number.isFinite(+p[1])).map(p => [ts(p[0]), +p[1]]).sort((a, b) => a[0] - b[0]),
  })).filter(s => s.pts.length);
  if (!series.length) { empty(svg, W, H, o.empty); return; }
  const hasR = series.some(s => s.axis === "r");
  const P = { l: 54, r: hasR ? 54 : 14, t: 12, b: 26 };
  const x0 = Math.min(...series.map(s => s.pts[0][0])), x1 = Math.max(...series.map(s => s.pts[s.pts.length - 1][0]));
  const sx = linScale(x0, x1, P.l, W - P.r);
  const axes = {};
  for (const a of ["l", "r", "free"]) {
    const ss = series.filter(s => (s.axis || "l") === a);
    if (!ss.length) continue;
    const vs = ss.flatMap(s => s.pts.map(p => p[1]));
    const [lo, hi] = padDomain(Math.min(...vs), Math.max(...vs));
    axes[a] = { sy: linScale(lo, hi, H - P.b, P.t), ticks: a === "free" ? [] : niceTicks(lo, hi, 5), fmt: ss[0].fmt || fmtNum };
  }
  const g = sv("g", {}, svg), base = axes.l || axes.r;
  for (const t of base.ticks) sv("line", { x1: P.l, x2: W - P.r, y1: base.sy(t), y2: base.sy(t), class: "c-grid" }, g);
  if (axes.l) for (const t of axes.l.ticks) text(g, P.l - 6, axes.l.sy(t) + 3, axes.l.fmt(t), "c-ax", "end");
  if (axes.r) for (const t of axes.r.ticks) text(g, W - P.r + 6, axes.r.sy(t) + 3, axes.r.fmt(t), "c-ax", "start");
  for (const tk of timeTicks(x0, x1)) {
    text(g, sx(tk.t), H - 8, tk.label, "c-ax", "middle");
    sv("line", { x1: sx(tk.t), x2: sx(tk.t), y1: H - P.b, y2: H - P.b + 4, class: "c-grid" }, g);
  }
  for (const s of series) {
    const ax = axes[s.axis || "l"];
    const d = s.pts.map((p, i) => (i ? "L" : "M") + sx(p[0]).toFixed(1) + " " + ax.sy(p[1]).toFixed(1)).join("");
    sv("path", { d, fill: "none", "stroke-linejoin": "round", "stroke-linecap": "round",
      style: `stroke:${s.color || PAL.blue};stroke-width:${s.width || 1.6};${s.dash ? `stroke-dasharray:${s.dash};` : ""}${s.axis === "free" ? "opacity:.5;" : ""}` }, svg);
  }
  const hl = sv("line", { y1: P.t, y2: H - P.b, class: "c-hl", style: "display:none" }, svg);
  const dots = series.map(s => sv("circle", { r: 3, style: `fill:${s.color || PAL.blue};display:none` }, svg));
  wireTip(svg, box, tip, W, mx => {
    if (mx < P.l || mx > W - P.r) return null;
    const t = sx.inv(mx);
    let html = "", tAt = null;
    series.forEach((s, i) => {
      const p = nearest(s.pts, t);
      if (tAt === null || Math.abs(p[0] - t) < Math.abs(tAt - t)) tAt = p[0];
      const far = Math.abs(p[0] - t) > 5 * 864e5;               // series that stops earlier than the cursor
      dots[i].style.display = far ? "none" : "";
      dots[i].setAttribute("cx", sx(p[0]));
      dots[i].setAttribute("cy", axes[s.axis || "l"].sy(p[1]));
      html += row(s.color || PAL.blue, s.name, (s.fmt || fmtNum)(p[1]) + (far ? ` <em>${iso(p[0])}</em>` : ""));
    });
    hl.setAttribute("x1", sx(tAt)); hl.setAttribute("x2", sx(tAt)); hl.style.display = "";
    return `<b>${iso(tAt)}</b>` + html;
  }, () => { hl.style.display = "none"; dots.forEach(d => { d.style.display = "none"; }); });
  if (o.legend !== false) legend(box, series.map(s => ({ name: s.name, color: s.color || PAL.blue, dash: s.dash })));
}

/* ---------------------------------------------------------------- step chart (rating history)
   Single series: `pts` [{date, code}] with the 10-per-notch code; the level holds until the next action.
   Multi-series: `series` [{name, pts, color, labelOf}] — one line per agency on one shared notch axis (axis
   labels from `labelOf`, each series' tooltip in its own spelling); lines at the same notch are nudged apart
   by a couple of pixels so two agencies on one level both stay visible. A one-point trail draws as a flat
   line from its date. `end` extends the last level to the as-of date; the IG/HY boundary (between 660 and
   650) is drawn when in range. */
export function stepChart(box, o = {}) {
  const H = o.height || 190, { svg, tip, W } = frame(box, H);
  const prep = pts => {
    const p = (pts || []).filter(x => x && x.code != null && x.date)
      .map(x => ({ t: ts(x.date), code: +x.code, date: String(x.date).slice(0, 10) })).sort((a, b) => a.t - b.t);
    return p.filter((x, i) => !i || x.code !== p[i - 1].code);
  };
  const labelOf = o.labelOf || String;
  const series = (o.series ? o.series.map(s => ({ ...s, pts: prep(s.pts) })) : [{ name: o.name, pts: prep(o.pts), color: o.color }])
    .filter(s => s.pts.length).map(s => ({ ...s, color: s.color || PAL.blue, labelOf: s.labelOf || labelOf }));
  if (!series.length) { empty(svg, W, H, o.empty || "no rating history"); return; }
  const all = series.flatMap(s => s.pts), n = series.length;
  const P = { l: 46, r: 16, t: 14, b: 26 };
  const tFirst = Math.min(...all.map(p => p.t)), tLast = Math.max(...all.map(p => p.t));
  const tEnd = Math.max(o.end ? ts(o.end) : 0, tLast + 864e5);
  const span = Math.max(tEnd - tFirst, 180 * 864e5);
  const x0 = tFirst - span * 0.04, x1 = tEnd + span * 0.02;
  const sx = linScale(x0, x1, P.l, W - P.r);
  const codes = all.map(p => p.code), cLo = Math.min(...codes) - 10, cHi = Math.max(...codes) + 10;
  const sy = linScale(cLo, cHi, H - P.b, P.t);
  const notches = [];
  for (let c = Math.ceil(cLo / 10) * 10; c <= cHi + 1e-6; c += 10) notches.push(c);
  const every = notches.length > 9 ? 2 : 1;
  notches.forEach((c, i) => {
    sv("line", { x1: P.l, x2: W - P.r, y1: sy(c), y2: sy(c), class: "c-grid" }, svg);
    if (i % every === 0) text(svg, P.l - 6, sy(c) + 3, labelOf(c), "c-ax", "end");
  });
  if (655 > cLo && 655 < cHi) {
    sv("line", { x1: P.l, x2: W - P.r, y1: sy(655), y2: sy(655), class: "c-junk" }, svg);
    text(svg, P.l + 4, sy(655) + 10, "junk ↓", "c-ax", "start");
  }
  for (const tk of timeTicks(x0, x1, 7)) {
    text(svg, sx(tk.t), H - 8, tk.label, "c-ax", "middle");
    sv("line", { x1: sx(tk.t), x2: sx(tk.t), y1: H - P.b, y2: H - P.b + 4, class: "c-grid" }, svg);
  }
  const nudge = i => n > 1 ? (i - (n - 1) / 2) * 2.4 : 0;
  series.forEach((s, si) => {
    const dy = nudge(si); let d = "";
    s.pts.forEach((p, i) => {
      const x = sx(p.t), y = sy(p.code) + dy;
      d += i ? `V${y.toFixed(1)}` : `M${x.toFixed(1)} ${y.toFixed(1)}`;
      d += `H${(i < s.pts.length - 1 ? sx(s.pts[i + 1].t) : sx(tEnd)).toFixed(1)}`;
    });
    sv("path", { d, fill: "none", "stroke-linejoin": "round", style: `stroke:${s.color};stroke-width:1.8;${s.dash ? `stroke-dasharray:${s.dash};` : ""}` }, svg);
  });
  series.forEach((s, si) => {
    const dy = nudge(si);
    s.pts.forEach((p, i) => {
      const up = i ? p.code > s.pts[i - 1].code : null;
      sv("circle", { cx: sx(p.t), cy: sy(p.code) + dy, r: i ? 3.8 : 2.6,
        style: `fill:${up == null ? PAL.muted : up ? PAL.green : PAL.red};stroke:${n > 1 ? s.color : "var(--panel)"};stroke-width:1.2` }, svg);
    });
  });
  const levelAt = (pts, t) => { let c = null; for (const p of pts) { if (p.t <= t) c = p; else break; } return c; };
  wireTip(svg, box, tip, W, mx => {
    let best = null, bd = 14;
    series.forEach(s => s.pts.forEach((p, i) => { const dx = Math.abs(sx(p.t) - mx); if (dx < bd) { bd = dx; best = { s, p, i }; } }));
    if (!best) return null;
    const { s, p, i } = best, q = s.pts[i - 1], k = q ? (p.code - q.code) / 10 : 0;
    let html = `<b>${p.date}</b>` + row(q ? (k > 0 ? PAL.green : PAL.red) : s.color,
      (n > 1 ? s.name + " " : "") + (q ? `${s.labelOf(q.code)} → ${s.labelOf(p.code)}` : `${s.labelOf(p.code)} (start of trail)`), q ? (k > 0 ? "+" : "") + k : "");
    if (n > 1) for (const t of series) { if (t === s) continue; const l = levelAt(t.pts, p.t); html += row(t.color, t.name, l ? t.labelOf(l.code) : "—"); }
    return html;
  });
  if (o.series && o.legend !== false) legend(box, series.map(s => ({ name: s.name, color: s.color, dash: s.dash })));
}

/* ---------------------------------------------------------------- diverging bars (monthly actions)
   `up` counts rise above zero (green), `down` counts hang below (red); the `upIn`/`downIn` subsets
   (rising stars / fallen angels) are drawn as a solid base segment inside the lighter bar. `tipRows(i)`
   may return extra tooltip rows for bar i (the per-agency split). */
export function barChart(box, o = {}) {
  const H = o.height || 230, { svg, tip, W } = frame(box, H);
  const cats = o.cats || [];
  if (!cats.length) { empty(svg, W, H, o.empty); return; }
  const up = o.up || [], down = o.down || [], upIn = o.upIn || [], downIn = o.downIn || [];
  const P = { l: 40, r: 12, t: 14, b: 26 };
  const maxU = Math.max(1, ...up.map(v => v || 0)), maxD = Math.max(1, ...down.map(v => v || 0));
  const ticks = niceTicks(-maxD, maxU, 6);
  const yLo = Math.min(-maxD, ...ticks), yHi = Math.max(maxU, ...ticks);
  const sy = linScale(yLo, yHi, H - P.b, P.t);
  const slot = (W - P.l - P.r) / cats.length, bw = Math.max(2, slot * 0.64);
  const sx = i => P.l + slot * (i + 0.5);
  for (const t of ticks) {
    sv("line", { x1: P.l, x2: W - P.r, y1: sy(t), y2: sy(t), class: t === 0 ? "c-zero" : "c-grid" }, svg);
    text(svg, P.l - 6, sy(t) + 3, String(Math.abs(t)), "c-ax", "end");
  }
  const every = Math.max(1, Math.ceil(cats.length / 12));
  cats.forEach((c, i) => {
    if (i % every === 0) text(svg, sx(i), H - 8, o.catLabel ? o.catLabel(c) : c, "c-ax", "middle");
    const x = sx(i) - bw / 2;
    if (up[i] > 0) {
      sv("rect", { x, y: sy(up[i]), width: bw, height: sy(0) - sy(up[i]), style: `fill:${PAL.green};opacity:.55` }, svg);
      if (upIn[i] > 0) sv("rect", { x, y: sy(upIn[i]), width: bw, height: sy(0) - sy(upIn[i]), style: `fill:${PAL.green}` }, svg);
    }
    if (down[i] > 0) {
      sv("rect", { x, y: sy(0), width: bw, height: sy(-down[i]) - sy(0), style: `fill:${PAL.red};opacity:.55` }, svg);
      if (downIn[i] > 0) sv("rect", { x, y: sy(0), width: bw, height: sy(-downIn[i]) - sy(0), style: `fill:${PAL.red}` }, svg);
    }
  });
  const band = sv("rect", { y: P.t, height: H - P.t - P.b, width: slot, class: "c-band", style: "display:none" }, svg);
  wireTip(svg, box, tip, W, mx => {
    const i = Math.floor((mx - P.l) / slot);
    if (i < 0 || i >= cats.length) return null;
    band.setAttribute("x", P.l + slot * i); band.style.display = "";
    return `<b>${cats[i]}</b>` + row(PAL.green, "upgrades", up[i] ?? 0) + row(PAL.green, "→ IG (rising stars)", upIn[i] ?? 0)
      + row(PAL.red, "downgrades", down[i] ?? 0) + row(PAL.red, "→ junk (fallen angels)", downIn[i] ?? 0) + (o.tipRows ? o.tipRows(i) || "" : "");
  }, () => { band.style.display = "none"; });
  if (o.legend !== false) legend(box, [
    { name: "upgrades", color: PAL.green, hollow: true }, { name: "of which rising stars (→ IG)", color: PAL.green },
    { name: "downgrades", color: PAL.red, hollow: true }, { name: "of which fallen angels (→ junk)", color: PAL.red },
  ]);
}

/* ---------------------------------------------------------------- scatter with overlay lines
   points: [{x, y, label, hollow, color, r}]; lines: [{name, pts:[[x,y]…], color, dash, width}];
   xTicks: optional [{v,label}] for an ordinal axis (the tenor axis of the Treasury curve). */
export function scatterChart(box, o = {}) {
  const H = o.height || 280, { svg, tip, W } = frame(box, H);
  const pts = (o.points || []).filter(p => Number.isFinite(p.x) && Number.isFinite(p.y));
  const lines = (o.lines || []).map(l => ({ ...l, pts: (l.pts || []).filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1])).sort((a, b) => a[0] - b[0]) }))
    .filter(l => l.pts.length > 1);
  if (!pts.length && !lines.length) { empty(svg, W, H, o.empty); return; }
  const xs = [...pts.map(p => p.x), ...lines.flatMap(l => l.pts.map(p => p[0]))];
  const ys = [...pts.map(p => p.y), ...lines.flatMap(l => l.pts.map(p => p[1]))];
  const P = { l: 50, r: 16, t: 14, b: 30 };
  const [xlo, xhi] = o.xDomain || padDomain(Math.min(...xs), Math.max(...xs), 0.04);
  const [ylo, yhi] = o.yDomain || padDomain(Math.min(...ys), Math.max(...ys), 0.08);
  const sx = linScale(xlo, xhi, P.l, W - P.r), sy = linScale(ylo, yhi, H - P.b, P.t);
  const yFmt = o.yFmt || fmtNum, xFmt = o.xFmt || fmtNum;
  for (const t of niceTicks(ylo, yhi, 5)) {
    sv("line", { x1: P.l, x2: W - P.r, y1: sy(t), y2: sy(t), class: "c-grid" }, svg);
    text(svg, P.l - 6, sy(t) + 3, yFmt(t), "c-ax", "end");
  }
  const xt = o.xTicks || niceTicks(xlo, xhi, 8).map(v => ({ v, label: xFmt(v) }));
  for (const tk of xt) {
    if (tk.v < xlo || tk.v > xhi) continue;
    sv("line", { x1: sx(tk.v), x2: sx(tk.v), y1: H - P.b, y2: H - P.b + 4, class: "c-grid" }, svg);
    text(svg, sx(tk.v), H - 9, tk.label, "c-ax", "middle");
  }
  if (o.xLabel) text(svg, W - P.r, H - P.b - 5, o.xLabel, "c-lab", "end");
  if (o.yLabel) text(svg, P.l + 4, P.t + 4, o.yLabel, "c-lab", "start");
  for (const l of lines) {
    const d = l.pts.map((p, i) => (i ? "L" : "M") + sx(p[0]).toFixed(1) + " " + sy(p[1]).toFixed(1)).join("");
    sv("path", { d, fill: "none", "stroke-linejoin": "round",
      style: `stroke:${l.color || PAL.muted};stroke-width:${l.width || 1.5};${l.dash ? `stroke-dasharray:${l.dash};` : ""}` }, svg);
    if (l.dots) for (const p of l.pts) sv("circle", { cx: sx(p[0]), cy: sy(p[1]), r: 3, style: `fill:${l.color || PAL.muted}` }, svg);
  }
  for (const p of pts) {
    const c = p.color || PAL.blue;
    sv("circle", { cx: sx(p.x), cy: sy(p.y), r: p.r || 3.6,
      style: p.hollow ? `fill:var(--panel);stroke:${c};stroke-width:1.5` : `fill:${c};opacity:.85` }, svg);
  }
  const ring = sv("circle", { r: 6, class: "c-ring", style: "display:none" }, svg);
  wireTip(svg, box, tip, W, (mx, my) => {
    let best = null, bd = 12;
    for (const p of pts) { const dd = Math.hypot(sx(p.x) - mx, sy(p.y) - my); if (dd < bd) { bd = dd; best = p; } }
    if (!best) { ring.style.display = "none"; return null; }
    ring.setAttribute("cx", sx(best.x)); ring.setAttribute("cy", sy(best.y)); ring.style.display = "";
    return o.tipOf ? o.tipOf(best) : `<b>${best.label || ""}</b>` + row(best.color || PAL.blue, xFmt(best.x), yFmt(best.y));
  }, () => { ring.style.display = "none"; });
  if (o.legend) legend(box, o.legend);
}
