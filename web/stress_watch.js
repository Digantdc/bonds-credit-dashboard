/* stress_watch.js — "Credit stress watch" card on the Home tab: Oracle + CoreWeave senior notes (2026-12-07).
   Reads data/stress_watch.json (pipeline/stress_watch.py): yield, spread over the matching-maturity Treasury, and the
   one-day change in each, with a 20-session spread sparkline. Hook-in module: ZERO app.js edits — it waits for the
   Home view's verdict block and inserts the card after it. Delete this script tag (+ its css) in index.html to undo.
   Ship switch: PUBLIC_ON (false = localhost only until the owner says "publish stress watch"). */
(function () {
  "use strict";
  const PUBLIC_ON = false;
  const LOCAL = /^(127\.0\.0\.1|localhost|\[::1\]|::1)$/.test(location.hostname);
  if (!(PUBLIC_ON || LOCAL)) return;

  let DOC = null, LOADING = null;
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const f = (v, d = 2) => (v == null ? "—" : Number(v).toFixed(d));
  const sgn = (v, d = 0, u = "") => (v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "±") + Math.abs(v).toFixed(d) + u);
  /* widening spread / rising yield / falling price = stress (red); the reverse = relief (green). ±2bp = flat. */
  const cls = (v, flat = 2) => (v == null || Math.abs(v) < flat ? "flat" : v > 0 ? "wid" : "tig");
  const pcls = v => (v == null || Math.abs(v) < 0.05 ? "flat" : v < 0 ? "wid" : "tig");

  function spark(pts) {
    if (!pts || pts.length < 2) return "";
    const ys = pts.map(p => p[1]), lo = Math.min(...ys), hi = Math.max(...ys), W = 96, H = 22, span = hi - lo || 1;
    const xy = ys.map((y, i) => `${(i / (ys.length - 1) * W).toFixed(1)},${(H - 2 - (y - lo) / span * (H - 4)).toFixed(1)}`);
    const up = ys[ys.length - 1] >= ys[0];
    return `<svg class="swk ${up ? "wid" : "tig"}" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">` +
      `<polyline points="${xy.join(" ")}" fill="none" stroke-width="1.5"/><circle cx="${xy[xy.length - 1].split(",")[0]}" cy="${xy[xy.length - 1].split(",")[1]}" r="2"/></svg>`;
  }

  function verdict(d) {
    const o = d.issuers.ORCL, c = d.issuers.CRWV, bits = [];
    if (o) bits.push(`Oracle ${f(o.avg_spread_bp, 0)} bp over Treasuries (${sgn(o.avg_d_spread_bp, 0, " bp")} on the day, ${sgn(o.avg_d5_spread_bp, 0, " bp")} over 5 sessions)`);
    if (c) bits.push(`CoreWeave ${f(c.avg_spread_bp, 0)} bp (${sgn(c.avg_d_spread_bp, 0, " bp")}, ${sgn(c.avg_d5_spread_bp, 0, " bp")} over 5)`);
    const tone = c && c.avg_spread_bp >= 1000 ? "CoreWeave trades at distressed levels (1,000 bp+)" : "";
    return bits.join(" · ") + (tone ? ` — ${tone}.` : ".");
  }

  function bar(v, max) {   // inline spread bar, scaled to the widest spread on the card
    const w = v == null ? 0 : Math.max(2, Math.min(100, v / max * 100));
    return `<span class="swbar"><i style="width:${w.toFixed(0)}%"></i></span>`;
  }

  function card(d) {
    const rows = d.issues.filter(r => !r.missing);
    const max = Math.max(...rows.map(r => r.spread_bp || 0), 1);
    const miss = d.issues.filter(r => r.missing).map(r => r.label);
    const body = rows.map(r => `<tr data-go="#issuer=${esc(r.ticker)}" title="${esc(r.note)} · ${esc(r.isin)} · ${esc(r.sym)}">
      <td class="l"><b>${esc(r.issuer)}</b> ${esc(String(r.coupon))}% ${esc(r.maturity.slice(0, 4))}${r.stale ? ' <span class="swstale">stale</span>' : ""}</td>
      <td>${f(r.ytm)}%</td><td class="${cls(r.d_ytm_bp)}">${sgn(r.d_ytm_bp)}</td>
      <td class="sp"><span class="spw">${bar(r.spread_bp, max)}<b>${f(r.spread_bp, 0)}</b></span></td><td class="${cls(r.d_spread_bp)}">${sgn(r.d_spread_bp)}</td>
      <td class="${cls(r.d5_spread_bp, 5)}">${sgn(r.d5_spread_bp)}</td>
      <td class="dim">${f(r.ust_yield)}% · ${f(r.ust_years, 1)}y</td>
      <td>${f(r.price, 2)}</td><td class="${pcls(r.d_price)}">${sgn(r.d_price, 2)}</td>
      <td>${spark(r.spark)}</td></tr>`).join("");
    return `<section class="swatch" id="stress-watch">
      <div class="swhead"><h3>Credit stress watch <span class="dim">Oracle · CoreWeave senior notes · as of ${esc(d.as_of || "—")}</span></h3>
        <span class="swkey"><i class="wid"></i>widening / stress <i class="tig"></i>tightening / relief</span></div>
      <p class="swv">${esc(verdict(d))}</p>
      <div class="swscroll"><table class="swt"><thead><tr>
        <th class="l">Bond</th><th>Yield</th><th title="Change in yield since the previous session, basis points">Δ1d bp</th>
        <th title="Bond yield minus the US Treasury yield interpolated at the bond's remaining years, same day">Spread vs UST bp</th>
        <th title="Change in spread since the previous session">Δ1d</th><th title="Change in spread over the last 5 sessions">Δ5d</th>
        <th title="The matching Treasury yield and the maturity it was read at">UST match</th><th>Price</th><th>Δ1d</th>
        <th title="Spread over the last 20 sessions">20d spread</th></tr></thead><tbody>${body}</tbody></table></div>
      <p class="swnote dim">TradingView chart bars (daily close; free feed) · Treasury = TVC US01Y–US30Y, linear by years left ·
        CoreWeave lines are the RegS notes listed in Frankfurt (thin prints: one-day moves are noisy, read Δ5d) ·
        not shown: CoreWeave's convertibles, its EUR 2032 note, and the $4.3B delayed-draw term loan (SOFR+300, no public quote)${miss.length ? ` · no bars this run: ${esc(miss.join(", "))}` : ""}.</p>
    </section>`;
  }

  function load() {
    if (DOC || LOADING) return LOADING || Promise.resolve(DOC);
    LOADING = fetch("data/stress_watch.json", { cache: "no-store" }).then(r => (r.ok ? r.json() : null))
      .then(d => (DOC = d)).catch(() => null);
    return LOADING;
  }

  function onHome() {
    const h = location.hash;
    return !h || h === "#" || /^#tab=home\b/.test(h);
  }

  function mount() {
    if (!onHome()) return;
    const main = document.getElementById("main"), v = main && main.querySelector("section.verdict");
    if (!v || document.getElementById("stress-watch")) return;
    load().then(d => {
      if (!d || !d.issues || document.getElementById("stress-watch") || !main.contains(v)) return;
      v.insertAdjacentHTML("afterend", card(d));
      const el = document.getElementById("stress-watch");
      el.addEventListener("click", e => { const tr = e.target.closest("tr[data-go]"); if (tr) location.hash = tr.dataset.go; });
    });
  }

  const css = `
  .swatch{margin:12px 0 14px;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
  .swatch .swhead{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
  .swatch h3{margin:0;font-size:15px}.swatch h3 .dim{font-weight:400;font-size:12px;margin-left:6px}
  .swatch .swkey{margin-left:auto;font-size:11px;color:var(--muted);display:inline-flex;gap:6px;align-items:center}
  .swatch .swkey i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-left:6px}
  .swatch .swkey i.wid{background:var(--red)}.swatch .swkey i.tig{background:var(--green)}
  .swatch .swv{margin:6px 0 8px;font-size:13px}
  .swatch .swscroll{overflow-x:auto}
  .swatch table.swt{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:12.5px}
  .swatch .swt th{font-weight:600;color:var(--muted);text-align:right;padding:4px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
  .swatch .swt td{text-align:right;padding:5px 8px;border-bottom:1px solid var(--rowline,var(--line));white-space:nowrap}
  .swatch .swt .l{text-align:left}.swatch .swt tbody tr{cursor:pointer}.swatch .swt tbody tr:hover{background:var(--hover,var(--panel2))}
  .swatch .swt td.wid{color:var(--red)}.swatch .swt td.tig{color:var(--green)}.swatch .swt td.flat{color:var(--muted)}
  .swatch .swt td.sp .spw{display:inline-flex;align-items:center;gap:8px}.swatch .swt td.sp b{min-width:3.2em;text-align:right}
  .swatch .swbar{display:inline-block;width:90px;height:7px;border-radius:4px;background:var(--track,var(--panel2));overflow:hidden}
  .swatch .swbar i{display:block;height:100%;background:var(--orange,var(--amber));opacity:.85}
  .swatch svg.swk polyline{stroke:var(--muted)}.swatch svg.swk.wid circle{fill:var(--red)}.swatch svg.swk.tig circle{fill:var(--green)}
  .swatch .swstale{font-size:10px;padding:1px 5px;border-radius:6px;background:var(--amber);color:#000;margin-left:4px}
  .swatch .swnote{margin:8px 0 0;font-size:11px;line-height:1.45}`;
  const st = document.createElement("style");
  st.id = "stress-watch-css";
  st.textContent = css;
  document.head.appendChild(st);

  const start = () => {
    const main = document.getElementById("main");
    if (!main) return;
    new MutationObserver(mount).observe(main, { childList: true });
    window.addEventListener("hashchange", () => setTimeout(mount, 0));
    mount();
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
  window.StressWatch = { PUBLIC_ON, mount };
})();
