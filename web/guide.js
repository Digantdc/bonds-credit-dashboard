/* guide.js — "Reading a bond rating": the agency ladders, default-rate ballparks, label conventions and a
   worked spread example, rendered as the first section of the About tab (#tab=about&sec=guide).
   `calib` is curve.json's calibration for one maturity bucket (code -> {median, n}), used to show what each
   junk notch trades at today next to the long-run default arithmetic. */

const LT = [
  ["Aaa", "AAA", "AAA", "ig", "Investment grade", "Repayment capacity is about as strong as it gets (US Treasuries, Microsoft, J&amp;J)", "~0.00%", "~0.7%"],
  ["Aa1 / Aa2 / Aa3", "AA+ / AA / AA−", "AA+ / AA / AA−", "ig", "Investment grade", "Very strong; a severe shock would not threaten payment", "~0.02–0.03%", "~0.9%"],
  ["A1 / A2 / A3", "A+ / A / A−", "A+ / A / A−", "ig", "Investment grade", "Strong, but somewhat more sensitive to a bad economy", "~0.05–0.06%", "~1.7%"],
  ["Baa1 / Baa2 / Baa3", "BBB+ / BBB / BBB−", "BBB+ / BBB / BBB−", "ig", "Investment grade (lowest rung)", "Adequate. Baa3/BBB− is the last IG notch — one downgrade makes it a “fallen angel”", "~0.15%", "~3.7%"],
  ["Ba1 / Ba2 / Ba3", "BB+ / BB / BB−", "BB+ / BB / BB−", "hy", "High yield (“junk”)", "Speculative; survives today, vulnerable to a downturn", "~0.6–0.9%", "~13%"],
  ["B1 / B2 / B3", "B+ / B / B−", "B+ / B / B−", "hy", "High yield", "Currently paying, but the business or balance sheet is fragile", "~3.2%", "~26%"],
  ["Caa1 / Caa2 / Caa3", "CCC+ / CCC / CCC−", "CCC+ / CCC / CCC−", "dis", "Distressed", "Default is a live possibility; depends on favourable conditions", "~9.5% (Moody's Caa–C) to ~27% (S&amp;P CCC/C)", "~45–50%"],
  ["Ca", "CC", "CC", "dis", "Distressed", "Default is highly likely / very near", "very high", "—"],
  ["C", "C", "C", "dis", "Distressed", "Default imminent or filed, minimal recovery expected", "very high", "—"],
  ["—", "D (or SD)", "RD / D", "def", "Default", "Has missed a payment. SD = selective default (one obligation), RD = restricted default", "—", "—"],
];
const ST = [
  ["P-1 (Prime-1)", "A-1+ / A-1", "F1+ / F1", "A−/A2 and above"],
  ["P-2", "A-2", "F2", "A−/BBB+"],
  ["P-3", "A-3", "F3", "BBB/BBB−"],
  ["NP (Not Prime)", "B / C", "B / C", "BB+ and below"],
  ["—", "D", "RD / D", "In default"],
];
// the junk notches the worked example talks about, with their TradingView codes
const JUNK = [[650, "BB+"], [640, "BB"], [630, "BB−"], [620, "B+"], [610, "B"], [600, "B−"], [590, "CCC+"], [580, "CCC"]];

const ltRows = () => LT.map(r => `<tr class="${r[3]}"><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td><td>${r[4]}</td><td class="w">${r[5]}</td><td class="n">${r[6]}</td><td class="n">${r[7]}</td></tr>`).join("");
const stRows = () => ST.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td><td class="w">${r[3]}</td></tr>`).join("");

function todayLine(calib, bucketName) {
  if (!calib) return "";
  const chips = JUNK.map(([c, l]) => {
    const cell = calib[String(c)];
    return cell ? `<span class="tchip"><b>${l}</b> ${Math.round(cell.median)} bp <span class="dim">(${cell.n})</span></span>` : "";
  }).filter(Boolean).join("");
  return chips ? `<p class="note">Today's median g-spread by notch, ${bucketName} maturities, unsecured FINRA bonds (count in brackets): ${chips} — the Curve tab has every notch and bucket.</p>` : "";
}

export function guideHTML(calib, bucketName = "3–7y") {
  return `<section class="card about guide" id="guide">
    <h3>Reading a bond rating</h3>
    <p>A bond rating is one agency's opinion of how likely you are to get paid back. All three big agencies use the same ladder shape — a top rung (essentially no default risk) down to “already defaulted” — but spell the rungs differently. The single most important line on the ladder is between <b>BBB−/Baa3</b> and <b>BB+/Ba1</b>: above it is investment grade (IG), below it is high yield (junk). That line, not the individual notch, drives index membership, insurance-capital charges and who is allowed to hold the bond.</p>
    <h4>Long-term issuer / bond rating scale</h4>
    <div class="wrap gwrap"><table class="gt"><thead><tr><th class="l">Moody's</th><th class="l">S&amp;P</th><th class="l">Fitch</th><th class="l">Band</th><th class="l">What it means in plain English</th><th class="l">~1-yr default rate</th><th class="l">~10-yr cumulative</th></tr></thead><tbody>${ltRows()}</tbody></table></div>
    <p class="note">Default figures are long-run global-corporate averages (S&amp;P 1981–2023, Moody's 1983–2023), rounded — ballpark, not this year's number. The distressed row is not one population: Moody's Caa–C bucket is broad and includes a lot of Caa1, while S&amp;P's CCC/C is genuinely deep distress.</p>
    <h4>Short-term scale (commercial paper, ≤13 months)</h4>
    <div class="wrap gwrap"><table class="gt"><thead><tr><th class="l">Moody's</th><th class="l">S&amp;P</th><th class="l">Fitch</th><th class="l">Roughly maps to long-term</th></tr></thead><tbody>${stRows()}</tbody></table></div>
    <h4>Reading the rest of the label</h4>
    <ul>
      <li><b>Modifiers:</b> Moody's uses numbers (A1 best, A3 worst within A); S&amp;P and Fitch use signs (A+ best, A− worst). They are one “notch” apart. Aaa/AAA and Ca/C-and-below carry no modifier.</li>
      <li><b>Outlook vs Watch:</b> an Outlook (Positive / Stable / Negative) is a 1–2 year direction hint. CreditWatch / Rating Watch is a formal review, usually resolved in about 90 days — a much stronger signal.</li>
      <li><b>Notching within one issuer:</b> the issuer rating is a starting point; secured debt gets notched up and subordinated or hybrid debt notched down (typically 1–2 notches) for where it sits in the payment queue.</li>
      <li><b>Split ratings:</b> when agencies disagree (Ba1/BBB−), most bond indices use the middle of three or the lower of two — so one agency alone can push a bond out of an IG index and force selling.</li>
    </ul>
    <h4>Why the notch matters: a worked example</h4>
    <p>A BB bond quoted at a 250 bp spread over Treasuries. Expected credit loss ≈ 0.6% annual default × ~60% loss-given-default ≈ <b>36 bp</b>. So ~215 bp of that 250 is compensation for volatility, illiquidity and downgrade risk, not expected losses. At B the arithmetic flips harder: 3.2% × 60% ≈ <b>190 bp</b> of pure expected loss, so a B bond at 400 bp is paying far less net risk premium than the headline suggests. Read the spread columns with the ladder in mind: the same 250 bp is generous at BB and thin at B.</p>
    ${todayLine(calib, bucketName)}
    <h4>How this dashboard uses the ladder</h4>
    <dl>
      <dt>Codes</dt><dd>TradingView stores ratings as numbers, 10 per notch: 750 = AAA/Aaa, 660 = BBB−/Baa3 (last IG), 650 = BB+/Ba1, 600 = B−/B3, 590 = CCC+, 530 = D, 500 = not rated. Colour code everywhere (chips and the thin bar at the left of each row): greens for investment grade (deep green AAA–AA, green A, light green BBB, with BBB−/Baa3 outlined in amber as the last rung), amber BB, orange B, red CCC and below, dark red D, grey NR.</dd>
      <dt>Official</dt><dd>The harshest agency at issuer level (Moody's spelling when only Moody's rates). “Junk distance” counts notches above BB+/Ba1; a BBB− family sits one notch above junk.</dd>
      <dt>Market-implied</dt><dd>The notch whose median spread (same maturity bucket, today) is nearest the family's outstanding-weighted spread. ▼2 = the market prices the issuer two notches harsher than the agencies — the Oracle pattern; ▲ = kinder, a rising-star candidate or a stale rating.</dd>
      <dt>Fallen angel / rising star</dt><dd>A move by any agency across the 660/650 line, flagged on the Ratings tab; the watch boards on Home list families one notch either side of the line.</dd>
      <dt>Distressed</dt><dd>≥1,000 bp over Treasuries or ≥10% yield-to-worst — roughly where the CCC default arithmetic above lands, whatever the label says.</dd>
    </dl>
  </section>`;
}

/* "Reading an issuer page": the second About section (#tab=about&sec=issuerguide), linked from the issuer
   header. The rating guide above explains the ladder; this one explains the page the ladder is printed on —
   what each panel is for, the two ways to read a spread, and the questions the page is laid out to answer. */
export function issuerGuideHTML() {
  return `<section class="card about guide" id="issuerguide">
    <h3>Reading an issuer page</h3>
    <p>An issuer page is one company's debt laid next to its equity. Read top to bottom it answers four questions in order: <b>what does the company owe</b> (header), <b>what do the agencies think</b> (ratings), <b>what does the market think</b> (bond vs stock, peers), and <b>which bond would I actually buy</b> (curve, bond table). The panels are in that order on purpose. Since 2026-09-23 the page is split into three sections under the header and stock strip — <b>Overview</b> (ratings, actions, the two charts), <b>Peers</b> (the comp table) and <b>Bonds</b> (the bond table) — switched by the toggle there; the section you pick is remembered across issuers and carried in the link (<code>#issuer=T&amp;sec=peers</code>), while a bare <code>#issuer=T</code> always opens Overview.</p>

    <h4>First, the one distinction the whole page rests on</h4>
    <p>Every corporate yield is two things stacked: the government yield for that maturity (<b>rates</b>) plus the extra the market charges this borrower (<b>the spread</b>, quoted in basis points — 1 bp = 0.01%). They move for completely different reasons, and confusing them is the single most common misreading of a credit page.</p>
    <ul>
      <li><b>Price moves tell you about rates.</b> A bond maturing in 2038 has roughly 10 years of duration, so a 1-percentage-point rise in the 10-year Treasury knocks about 10% off its price <i>whatever the company does</i>. A falling bond price is usually a rates story.</li>
      <li><b>Spread moves tell you about credit.</b> If the spread is unchanged, the market's opinion of the company is unchanged, however far the price fell.</li>
    </ul>
    <p class="note">If you take one habit from this dashboard: watch the <b>Spread</b> column, not the <b>Wtd px</b> column. Price is contaminated by rates; spread is not.</p>

    <h4>Header and stock strip</h4>
    <p>Bond count, total face outstanding, the sub-issuers that face is split across, and the maturity range. Sub-issuer chips matter more than they look: a bank's holding company, its operating bank and its finance subsidiary are rated differently because they sit at different distances from the assets — <b>holdco debt is structurally subordinated</b>, i.e. it only gets paid after the operating company's own creditors. An agency action "on Morgan Stanley Bank NA" and one "on Morgan Stanley Finance LLC" can point in opposite directions without either being wrong.</p>
    <p>The stock strip is the equity read: 1D through 1Y, market cap and where the price sits in its 52-week range. Use it as context for the credit, not as a substitute — a −10% quarter in an up year is a pullback, not distress.</p>

    <h4>Ratings panel</h4>
    <p>Five boxes: the three agencies, the <b>Official</b> rating (the harshest of them, because that is the one an index or a mandate binds on), and the <b>Market-implied</b> rating — the notch whose median spread today is nearest this family's own spread. The sentence underneath states the <b>Gap</b> in words.</p>
    <ul>
      <li><b>Gap = 0</b> — the market agrees with the agencies. Nothing to arbitrage; the rating is the right anchor.</li>
      <li><b>Gap ▼ (market harsher)</b> — the market is pricing something the agencies have not printed yet. This is the column to screen on. Before believing it, check the bonds are not callable, not in an M&amp;A tender (tender pricing shows up as an absurdly tight or negative spread) and not stale.</li>
      <li><b>Gap ▲ (market kinder)</b> — either a rating that has not caught up with an improving business (a rising-star candidate) or a company whose bonds are scarce and bid for technical reasons.</li>
      <li><b>Split-rated</b> — the agencies disagree. For a name near the IG line this is not a detail: most indices take the middle of three or the lower of two, so one agency alone can force index selling.</li>
    </ul>

    <h4>Rating history</h4>
    <p>One step-line per agency; dots are actions, a flat line is a rating held since that date. Read the <b>shape, not the level</b>. A staircase down over years is a structurally deteriorating credit; a ratchet upward in single notches is a business that has been repairing itself. Remember the asymmetry: <b>agencies cut fast and raise slowly</b>, so a trail of small upgrades is a stronger statement than a trail of small downgrades.</p>
    <p class="note">Depth differs by agency. S&amp;P trails run back years, Fitch less often, and Moody's shows only its current rating with an effective date — TradingView keeps no Moody's back-history, so Moody's moves accumulate on this dashboard only from September 2026 onward.</p>

    <h4>Bond vs stock</h4>
    <p>The benchmark bond's price on the left axis, the stock close on the right, the 10-year Treasury yield faint behind them. The panel is not there to show the two lines agreeing — it is there to catch them <b>disagreeing</b>.</p>
    <ul>
      <li><b>Bond down, stock down, spread flat</b> — a rates move dressed as a credit event. Nothing to do.</li>
      <li><b>Stock flat, spread widening</b> — the credit market has seen something the equity market has not. Bondholders get no upside and all the default risk, so they price bad news first; credit usually <b>leads equity into</b> trouble and lags it out.</li>
      <li><b>Both falling and the spread widening</b> — confirmed deterioration. Worth asking whether the bonds, not the shares, are the better risk-adjusted expression.</li>
    </ul>

    <h4>Peers</h4>
    <p>The comp table: the same family-level numbers as the Universe screener, cut to a group, with the group's <b>median on the last row</b> and the issuer's own row tinted so it stays findable under any sort. Three cuts, and the counts on each chip tell you how big each set is before you click:</p>
    <dl>
      <dt>Industry</dt><dd>Same TradingView industry — the tightest set, and the right default when the bucket is a real one. It is not always: TradingView files Morgan Stanley under “Investment Managers” alongside boutiques a fiftieth its size.</dd>
      <dt>Sector</dt><dd>Same sector (the cockpit's GICS-style axis where the stock is in the cockpit universe). Broader, and usually the more honest bank/insurer/utility comparison.</dd>
      <dt>Same rating</dt><dd>Official rating within one notch, every sector — “who else trades like this credit”. Use it to ask whether a whole industry is cheap, not whether one company is.</dd>
    </dl>
    <p><b>Similar size only</b> (on by default) keeps families with between a fifth and five times the issuer's debt. A median taken over rivals an order of magnitude smaller is not a benchmark. A company whose group and European bond stack are separate families (Barclays, UBS, Deutsche Bank) is counted once, as its larger stack — hover the name to see which twin was folded in.</p>
    <p>Two delta columns, because there are two honest ways to compare a spread:</p>
    <ul>
      <li><b>Δ med</b> — weighted spread minus the peer median. What the market actually charges this borrower against the group. Duration is <i>not</i> held constant.</li>
      <li><b>Δ 10y</b> — the ~10-year bond's spread minus the peer median of the same. Same maturity point on every company, so the difference is credit and liquidity rather than term.</li>
    </ul>
    <p>When those two disagree, the <b>Dur</b> column is the reason. A company whose debt averages 9 years will show a wider weighted spread than one averaging 5 years at identical credit quality, simply because lending for longer costs more. Wider than the median is tinted red throughout — a spread gap reads as risk, not as return.</p>

    <h4>Duration, convexity, DV01 and DTS — the four risk numbers</h4>
    <dl>
      <dt>Macaulay vs modified duration</dt><dd><b>Macaulay</b> (Mac) is the present-value-weighted average time to the bond's payments, in years — a 10-year 5% bond pays coupons along the way, so its Macaulay is about 7.6 years, not 10. <b>Modified</b> (Dur) is Macaulay ÷ (1 + yield/payments a year) and is the number to trade with: a 1-point rise in yield moves the price about Dur %. Mac is always a little above Dur.</dd>
      <dt>Convexity (Cvx, years²)</dt><dd>How fast duration itself changes as yields move. Price against yield is a curve, not a line: a bond gains more on a 100 bp rally than it loses on a 100 bp sell-off, and the second-order price change is ½ × Cvx × Δy². Long, low-coupon bonds carry the most.</dd>
      <dt>DV01</dt><dd>Dollar value of a basis point: modified duration × dirty price ÷ 10,000 = price points of par per 1 bp of yield (≈ 0.07 on a 10-year bond near par). The issuer header shows the family's DV01 in dollars — Σ face × DV01 — what one basis point of parallel yield move does to the market value of the whole debt stack.</dd>
      <dt>DTS (duration × spread)</dt><dd>The standard measure of credit-spread risk. Spreads move proportionally, so a bond's loss on a widening is duration × spread × the % change: a 2-year bond at 300 bp and a 6-year bond at 100 bp both carry 600 DTS and lose about the same when spreads widen 10%. Ask "who carries the most credit risk" on DTS, not on spread alone.</dd>
      <dt>Rates vs credit in the price</dt><dd>The verdict line splits the weighted price into par + a rates part + a credit part. The rates part is where the bond would trade as government paper with the same coupons (coupons below today's government yields → a discount); the credit part is the rest, the market's charge for this borrower. A price of 82 that is −15 rates and −3 credit is a duration story; −3 rates and −15 credit is distress.</dd>
    </dl>

    <h4>Issuer curve</h4>
    <p>Every bond as a dot: yield-to-worst against years to maturity. Three references — the grey government curve (the risk-free floor), the dashed line for what same-rated peers trade at, and hollow markers for secured or pass-through paper, which is rated on its collateral rather than on the company.</p>
    <ul>
      <li><b>Dots above the dashed line</b> — the market wants more than this rating's going rate for that specific bond. Either cheap, or something is wrong with it (subordination, a call, thin liquidity).</li>
      <li><b>Dots below</b> — richer than its rating peers.</li>
      <li><b>The gap between grey and dashed</b> is the credit risk premium; <b>the slope of the grey line</b> is the term premium. Every yield on the page is one stacked on the other.</li>
      <li><b>An inverted spread curve</b> — short bonds trading wider than long ones — is one of the most reliable distress tells there is. It means the market fears a near-term event: a refinancing, a covenant, a liquidity wall. A normally upward-sloping spread curve means the market is only charging for time.</li>
    </ul>

    <h4>Questions this page is laid out to answer</h4>
    <ol>
      <li>Is the market kinder or harsher than the rating, and by how many notches? <span class="dim">(Gap)</span></li>
      <li>Is that a company story or a sector story? <span class="dim">(Peers — how many rivals also trade harsher than rated)</span></li>
      <li>Cheap or dear against real competitors, holding maturity constant? <span class="dim">(Δ 10y, then Dur to explain any gap with Δ med)</span></li>
      <li>How far is it from the junk line? <span class="dim">(the ratings panel counts the notches — BBB− to BB+ is a forced-seller cliff, A to A− is a rounding error)</span></li>
      <li>Is the direction of travel up or down? <span class="dim">(rating history shape; downgrades in the last 90 days)</span></li>
      <li>Does credit confirm or contradict the equity? <span class="dim">(bond vs stock, read on spread not price)</span></li>
      <li>Is the fear near-term or term-premium? <span class="dim">(issuer curve slope)</span></li>
      <li>Which entity am I actually lending to? <span class="dim">(sub-issuer chips, secured markers)</span></li>
    </ol>

    <h4>Before you believe any of it</h4>
    <p>Roughly two in five bonds on the FINRA tape last printed more than a day ago, and an illiquid bond carries a stale spread. <b>One wide dot is usually a bad quote; three wide dots is information.</b> The pipeline applies the same rule — a family needs at least three unsecured priced bonds and $1B of debt before it gets an implied rating or joins a peer median — and you should apply it with your eyes. Known distortions: callable short bank paper shows unreliable spreads; bonds priced to an M&amp;A tender show negative ones; airline pass-through trusts are rated on their aircraft, not their airline.</p>
  </section>`;
}
