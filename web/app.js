/* app.js — Bonds & Credit dashboard (localhost:8802). ES module, no libraries.
   Hash router (#tab=… | #issuer=T), module-scope data cache, seven tabs per docs/UI_SPEC.md.
   Heavy files (bonds.json ~10 MB columnar, actions.json, hist/*.json) load lazily on first need and are
   parsed once; tables are filtered and sorted in memory and rendered in slices, never 24k rows at once. */
import { lineChart, stepChart, barChart, scatterChart, PAL } from "./charts.js?v=4";
import { guideHTML, issuerGuideHTML } from "./guide.js?v=10";

/* ---------------------------------------------------------------- metric definitions (hover titles)
   One line per metric. Looked up by header text first (the same key can mean different things per table),
   then by column key. Every table header, KPI tile, stock-strip metric, ETF card and ratings box carries one. */
const TIP_H = {
  "Ticker": "Family key: the FINRA symbol root shared by the issuer's bonds; ROOT/WORD is a family split off a root that unrelated companies share.",
  "Stock": "Listed stock matched to the issuer family, with its last close.",
  "Stock 1D": "Stock price change over the last session, %.",
  "1D": "Stock price change over the last session, %.",
  "1M": "Stock price change over the last month, %.",
  "1Y": "Stock price change over the last year, %.",
  "Official": "Official rating: the harshest of S&P, Moody's and Fitch at issuer level (Moody's spelling when only Moody's rates).",
  "Official now": "The family's official rating as of this build, not at the time of the action.",
  "Implied": "Market-implied rating: the notch whose median spread (same maturity bucket, today) is nearest the family's outstanding-weighted g-spread.",
  "Gap": "Official minus implied, in notches: ▼2 = the market prices the issuer two notches harsher than the agencies; ▲ = kinder.",
  "Spread": "Outstanding-weighted g-spread of the family's unsecured priced bonds (1–30y), basis points over each bond's own government curve (Treasuries for USD, Bunds for EUR, gilts for GBP …).",
  "Mkt": "Where the family's bonds trade: US = FINRA/TRACE prints, EU = European exchange listings (last session's price), US+EU = both. Hover a cell for the currencies.",
  "Ccy": "Currency the bond is denominated in; its yield and g-spread are read against that currency's own government curve.",
  "Venue": "Exchange the quote comes from: FINRA (TRACE prints) or a European venue — hover a code for the exchange's name.",
  "Curve": "Government benchmark curve by currency (TradingView TVC symbols): DE Bunds for EUR, GB gilts for GBP, CH Swiss Confederation for CHF, then Sweden, Norway, Denmark, Australia, Canada; US Treasuries for reference.",
  "2Y": "Benchmark government yield at 2 years, %.",
  "5Y": "Benchmark government yield at 5 years, %.",
  "10Y": "Benchmark government yield at 10 years, %.",
  "30Y": "Benchmark government yield at 30 years, % (— where the market has no 30-year benchmark).",
  "10y": "g-spread of the family's bond nearest 10 years to maturity (within ±4 years), bp.",
  "Δ med": "This issuer's weighted g-spread minus the peer median, bp. Positive (red) = the market charges more than it charges the peer group; negative (green) = tighter than peers. Duration is NOT held constant — read it next to Δ 10y.",
  "Δ 10y": "Spread of the ~10-year bond minus the peer median of the same, bp. The duration-neutral comparison: same maturity point, so the difference is credit and liquidity, not term.",
  "Wtd px": "Outstanding-weighted bond price, % of par (100 = par).",
  "Min px": "Lowest-priced bond in the family, % of par. On long low-coupon bonds a low price is a rates artefact, not distress.",
  "Debt $B": "Outstanding face value of all the family's FINRA-listed bonds, $ billions.",
  "Outstanding $M": "Face value outstanding for this bond, $ millions — converted at today's FX for non-USD bonds; hover for the native face.",
  "Bonds": "Number of bonds in the family: FINRA-listed plus, for European families, exchange-listed bonds.",
  "1D bond": "Price change of the family's bonds over the session, %: volume-weighted over the bonds that traded (US); outstanding-weighted for exchange-quoted European families, which report no volume.",
  "Traded $M": "Face value traded in the session (TRACE prints, ~4 hours delayed), $ millions. European exchange quotes carry no traded volume (—) unless the venue reports one.",
  "Distressed $": "Face value of the family's bonds at ≥1,000 bp over Treasuries or ≥10% yield-to-worst.",
  "Last action": "Most recent rating change by any agency on the family's bonds: agency, date and from → to.",
  "Date": "Date the rating changed on the family's bonds (taken from the bond's rating trail, not the agency's press release).",
  "From → To": "Long-term rating before and after the action, in the agency's own spelling (Baa2 = BBB).",
  "Agency": "Rating agency behind the move: S&P from the scanner's per-bond rating trail; Moody's and Fitch from the issuer's bond page (largest unsecured bond).",
  "Notches": "Size of the rating move in notches (one notch = BBB to BBB−); negative = downgrade.",
  "Flags": "Fallen angel = crossed from investment grade to junk; Rising star = crossed into investment grade; Default = rated SD/D.",
  "Family": "Issuer family the bond belongs to (click to open the issuer page).",
  "Coupon": "Annual coupon rate, % of par.",
  "Maturity": "Final maturity date.",
  "Yrs": "Years to maturity.",
  "Price": "Price as % of par (100 = par). US bonds: the middle of the bid and ask, or the last trade where there is no two-sided quote. European listings: the last finished session's exchange price. A bond with no price for more than 5 days keeps its last one, tagged “old price”.",
  "1D%": "Bond price change over the last session, %.",
  "g-spread": "Yield-to-worst minus the bond's own currency government yield at the same maturity (Treasuries, Bunds, gilts …) on the day of the bond's price, bp. ≈ marks the pipeline's own arithmetic, used where TradingView has no figure or one more than 75 bp off.",
  "Dur": "Modified duration: approximate % price change for a one-point move in yield. ≈ marks a duration rebuilt from the coupon schedule where TradingView has none.",
  "Mac": "Macaulay duration, years: the present-value-weighted average time to the bond's payments. Always a little above the modified duration (Dur = Mac ÷ (1 + yield/payments a year)).",
  "Cvx": "Convexity, years²: how fast duration itself changes as yields move. Price against yield is a curve, so a bond gains more on a 100 bp rally than it loses on a 100 bp sell-off; the extra is ½ × Cvx × Δy². Rebuilt from the coupon schedule at the bond's own yield.",
  "DV01": "Dollar value of a basis point: price points of par per 1 bp move in yield = modified duration × dirty price ÷ 10,000 (≈ 0.07 on a 10-year bond near par).",
  "DTS": "Duration times spread: modified duration × g-spread (bp), the standard measure of credit-spread risk. Spreads move proportionally, so a 2-year bond at 300 bp and a 6-year bond at 100 bp both carry 600 DTS and lose about the same when spreads widen 10%.",
  "S&P": "S&P long-term rating on this bond.",
  "Moody's": "Moody's long-term rating on this bond.",
  "Fitch": "Fitch long-term rating on this bond.",
  "Rating": "Rating notch (S&P / Moody's spelling).",
  "Description": "Bond as named on TRACE: issuer, coupon and maturity.",
  "Bond": "Bond as named on TRACE: issuer, coupon and maturity.",
  "Tenor": "US Treasury benchmark tenor.",
  "Yield": "Benchmark Treasury yield, %.",
};
const TIP_K = {
  name: "Issuer family: the listed parent when matched, otherwise the legal issuer with the most debt.",
  issuer: "Legal entity named on the bond; a finance subsidiary or an acquired company's old paper can differ from the family.",
  ytw_w: "Outstanding-weighted yield-to-worst of the family's unsecured priced bonds, %.",
  ytw: "Yield-to-worst: the lowest yield across the bond's call and maturity dates at today's price, %.",
  implied: "Rating whose median spread in this maturity bucket is nearest this bond's spread.",
  chg: "Price change over the last session, %.",
};
const tipFor = c => c.tip || TIP_H[c.h] || TIP_K[c.k] || "";
/* Family-level risk columns share headers with the bond-level ones (Dur, DTS), so they carry explicit tips. */
const FAM_TIP = {
  dur_w: "Outstanding-weighted modified duration of the family's unsecured priced bonds, years — how far a 1-point move in yields moves the debt's price. The column that explains why two equally-rated companies trade at different weighted spreads.",
  mac_w: "Outstanding-weighted Macaulay duration, years.",
  cvx_w: "Outstanding-weighted convexity, years².",
  dts_w: "Outstanding-weighted duration × spread of the family's unsecured priced bonds: how much credit-spread risk a holder of this debt carries. Equal DTS = equal loss on a proportional spread widening, whatever the maturity mix — compare families on this, not on spread alone.",
  dv01_usd: "USD change in the market value of the family's whole debt stack per 1 bp parallel move in yields (Σ face × DV01). Size × duration in one number.",
};
/* Home tiles are the first thing read each morning, so each tip is three beats: what the number is, how to read
   the level, and what a move in it would mean. Long by design — the custom tooltip renders them in full. */
const KPI_TIP = {
  "US 2Y": "US Treasury 2-year yield — what the government pays to borrow for 2 years, and the market's best guess at the average policy rate over that window. Moves with rate-cut expectations more than with growth. Rising 2Y = the market pushing cuts further out. Every corporate yield on this dashboard sits on top of this curve.",
  "US 10Y": "US Treasury 10-year yield — the reference rate for long-term borrowing and the discount rate behind most valuation. It drives bond PRICES: a 10-year corporate bond loses roughly 1% of its price for every 10 bp this rises, whatever the company does. When you see bond prices falling here, check this first before concluding anything about credit.",
  "US 30Y": "US Treasury 30-year yield — the long end, driven by term premium (the extra investors demand for locking money up) and fiscal supply rather than by policy. 30Y rising while 2Y falls is a steepening curve: the classic signal that the market expects cuts now and inflation or heavy issuance later.",
  "IG median g-spread": "The typical investment-grade bond's yield premium over Treasuries, in basis points (1 bp = 0.01%). This is the price of corporate credit risk for the safe two-thirds of the market. Roughly: under 90 bp is a calm, expensive market; 120–150 bp is ordinary; over 200 bp means IG itself is being repriced, which historically precedes a recession more reliably than equities do. It is a median of individual bonds, so it runs tighter than published index OAS levels.",
  "HY median g-spread": "The typical junk bond's premium over Treasuries — the market's fear gauge for corporate credit, far more sensitive than the IG number. Verdict thresholds on this dashboard: under 300 bp tight (risk appetite is strong, and credit is expensive to buy), under 450 normal, under 700 wide, above that stressed. The RATIO to IG matters as much as the level: HY widening while IG holds is the early tell that trouble is confined to weak balance sheets; both widening together is systemic.",
  "LQD": "iShares iBoxx Investment Grade Corporate Bond ETF — the live tape for the IG market, holding ~2,700 high-grade corporate bonds at about 8 years duration. Use it as the real-time cross-check on the daily IG median above, which is computed from prints that are often days stale. Because its duration is long, LQD falls when Treasury yields rise even if credit is perfectly healthy — so read it against TLT, not on its own.",
  "HYG": "iShares iBoxx High Yield Corporate Bond ETF — the live junk-bond tape, ~1,200 bonds at about 3 years duration. The single most useful free risk-appetite signal there is. Because its duration is short, its moves are mostly CREDIT, not rates. The pairing to watch: HYG falling while LQD and TLT hold means genuine credit stress, and downgrades usually follow on the Ratings tab within weeks; all three falling together is just a rate move.",
  "JNK": "SPDR Bloomberg High Yield Bond ETF — HYG's twin, tracking the same junk market through a different index. Watching both filters out one fund's own flow noise: when HYG and JNK disagree, it is a fund-flow artefact; when they move together, it is the market.",
  "TLT": "iShares 20+ Year Treasury Bond ETF — a pure long-rate instrument with no credit risk at all, about 17 years duration. It is the control variable for this whole page: whatever TLT does is rates, so anything LQD or HYG does BEYOND TLT is credit.",
  "MOVE": "ICE BofA MOVE index — the implied volatility of Treasury options, i.e. the bond market's VIX: how much movement in interest rates the options market is pricing over the next month. Roughly: under 80 is calm, 100–130 is unsettled, over 150 is a rates market in disorder. It usually spikes BEFORE credit spreads widen, because a bond market that cannot price rates cannot price anything on top of them.",
  "Downgrades 30d": "Issuer-level rating cuts by S&P, Moody's or Fitch in the last 30 days, reconstructed from the rating trail on each issuer's bonds. Read it against upgrades, not alone: agencies cut fast and raise slowly, so downgrades persistently outnumbering upgrades is normal — it is the RATIO turning sharply that marks a credit cycle rolling over. Click through to the Ratings tab for the monthly bars and who moved.",
  "Upgrades 30d": "Issuer-level rating raises by S&P, Moody's or Fitch in the last 30 days. Upgrades are the rarer and therefore more informative signal: an agency raising a rating is committing to a view it will be slow to reverse. A rising-star crossing (BB+ into BBB−) matters far more than an ordinary notch, because index funds are forced to buy.",
  "Distressed issuers": "Companies with at least one bond trading at 1,000 bp or more over Treasuries, or a yield-to-worst of 10% or more — roughly the level at which the market is pricing a real chance of not being paid back, whatever the agency label says. Watch the count and the face value together: a rising count with flat face value is small caps in trouble; both rising means it is reaching larger balance sheets.",
  "Universe": "Every corporate issuer family on the FINRA/TRACE tape plus the cockpit's European issuers with exchange-listed bonds, with the bond count and total face value in USD. A 'family' groups all of one company's bonds and sub-issuers together — so JPMorgan's 761 bonds across 3 legal entities are one row, not 761.",
};
const STRIP_TIP = { "1D": "Stock change, last session, %.", "1W": "Stock change, one week, %.", "1M": "Stock change, one month, %.", "3M": "Stock change, three months, %.", "6M": "Stock change, six months, %.", "YTD": "Stock change, year to date, %.", "1Y": "Stock change, one year, %.", "Mkt cap": "Equity market capitalisation, $." };
/* The Curve tab's ETF strip and the Home tiles describe the same instruments — one text, so they can never drift apart. */
const ETF_TIP = { LQD: KPI_TIP.LQD, HYG: KPI_TIP.HYG, JNK: KPI_TIP.JNK, TLT: KPI_TIP.TLT, MOVE: KPI_TIP.MOVE };
const AG_TIP = { snp: "S&P long-term rating carried by the family's biggest unsecured bonds.", moodys: "Moody's long-term rating carried by the family's biggest unsecured bonds.", fitch: "Fitch long-term rating carried by the family's biggest unsecured bonds.", official: TIP_H["Official"], implied: TIP_H["Implied"] };

/* ---------------------------------------------------------------- markets, venues, currencies (US FINRA + European listings, 2026-09-23)
   bonds.json: mkt "US" | "EU", venue, ccy, out_ccy (native face; `out` is USD). issuers.json: mkt "US" | "EU" | "US+EU",
   ccys[], chg_w ("volume" | "outstanding"). curve.json: curves {DE02Y …} government yields by currency, fx {EUR: USD per unit}. */
const MKT_LONG = { US: "US — FINRA/TRACE prints", EU: "Europe — exchange-listed bonds, last session's price", "US+EU": "US FINRA prints and European exchange listings" };
const MKT_CHIPS = [["", "All markets", "Every family: US FINRA prints and European exchange listings."], ["US", "US", "Families with FINRA/TRACE-printed bonds (US and mixed US+EU families)."], ["EU", "Europe", "Families with bonds listed on European exchanges (EU-only and mixed US+EU families)."]];
const mktMatch = (m, want) => !want || (want === "EU" ? (m === "EU" || m === "US+EU") : (m !== "EU"));
const VENUE_NAME = { FINRA: "FINRA / TRACE — US OTC prints, ~4 hours delayed", SWB: "Börse Stuttgart", FWB: "Frankfurt Stock Exchange (Börse Frankfurt)", LUXSE: "Luxembourg Stock Exchange", DUS: "Börse Düsseldorf", MUN: "Börse München", GETTEX: "gettex (Bayerische Börse, Munich)", TRADEGATE: "Tradegate Exchange (Berlin)", HAM: "Börse Hamburg", SIX: "SIX Swiss Exchange (Zurich)", EURONEXT: "Euronext (Paris / Amsterdam / Brussels / Lisbon / Dublin / Oslo)", LSE: "London Stock Exchange", VIE: "Vienna Stock Exchange (Wiener Börse)" };
/* Government curve per currency: TVC country prefix in curve.json `curves` (DE02Y …) and the name used on charts. */
const CCY_GOV = { USD: ["US", "Treasury curve", "US Treasuries"], EUR: ["DE", "Bund curve", "German Bunds"], GBP: ["GB", "Gilt curve", "UK gilts"], CHF: ["CH", "Swiss Confederation curve", "Swiss Confederation bonds"],
  SEK: ["SE", "Swedish government curve", "Swedish government bonds"], NOK: ["NO", "Norwegian government curve", "Norwegian government bonds"], DKK: ["DK", "Danish government curve", "Danish government bonds"],
  AUD: ["AU", "Australian government curve", "Australian government bonds"], CAD: ["CA", "Canadian government curve", "Canadian government bonds"] };
const CURVE_ROWS = [["US", "US", "Treasuries", "USD"], ["DE", "DE", "Bunds", "EUR"], ["GB", "GB", "Gilts", "GBP"], ["CH", "CH", "Swiss Confederation", "CHF"], ["SE", "SE", "Sweden", "SEK"], ["NO", "NO", "Norway", "NOK"], ["DK", "DK", "Denmark", "DKK"], ["AU", "AU", "Australia", "AUD"], ["CA", "CA", "Canada", "CAD"]];
const venueCell = v => v ? `<span class="vn" title="${esc(VENUE_NAME[v] || v)}">${esc(v)}</span>` : NA;
/* Family market cell: plain text US / EU / US+EU, the currency list as a tiny muted suffix (USD-only families stay bare), everything in the hover. */
function mktCell(r) {
  const m = r.mkt || "US", cc = r.ccys || [], w = (r.chg_w ?? ISS.byT.get(r.t)?.chg_w) === "outstanding";
  const sfx = cc.length && !(cc.length === 1 && cc[0] === "USD") ? ` <small class="ccys">${esc(cc.slice(0, 3).join(" "))}${cc.length > 3 ? ` +${cc.length - 3}` : ""}</small>` : "";
  const title = `${MKT_LONG[m] || m}${cc.length ? ` · currencies: ${cc.join(", ")}` : ""}${w ? " · 1D bond move outstanding-weighted (exchange quotes carry no volume)" : ""}`;
  return `<span class="mk" title="${esc(title)}">${esc(m)}</span>${sfx}`;
}
/* 1D bond move: volume-weighted where bonds traded; families whose move is outstanding-weighted say so on hover. */
function chgVCell(r) {
  const s = signed(r.chg_v, 2), w = r.chg_w ?? ISS.byT.get(r.t)?.chg_w;
  return w === "outstanding" ? `<span title="outstanding-weighted: exchange quotes carry no traded volume, so every quoted bond counts by its face">${s}</span>` : s;
}
/* Traded face: "—" with a reason for European-only families, whose exchange quotes carry no volume. */
function tradedCell(r) {
  if (isNum(r.vol) && r.vol > 0) return f.mn(r.vol);
  const m = r.mkt ?? ISS.byT.get(r.t)?.mkt;
  return m === "EU" ? '<span class="na" title="exchange quotes, no traded volume">—</span>' : f.mn(r.vol);
}
/* Issuer header chip: "EU · EUR GBP USD" — the family's market(s) and the currencies its bonds are denominated in. */
function mktChip(r) {
  if (!r.mkt) return "";
  const cc = r.ccys || [];
  const title = `${MKT_LONG[r.mkt] || r.mkt}${cc.length ? ` · bonds denominated in ${cc.join(", ")}` : ""}${r.chg_w === "outstanding" ? " · 1D bond move outstanding-weighted (exchange quotes carry no volume)" : ""}`;
  return `<span class="chip mk" title="${esc(title)}">${esc(r.mkt)}${cc.length ? ` · ${esc(cc.join(" "))}` : ""}</span>`;
}


const DATA = "data/";
const TABS = [
  { id: "home", label: "Home" }, ...(window.Invest?.live?.() ? [{ id: "invest", label: "Invest" }] : []), { id: "issuer", label: "Issuer" }, { id: "ratings", label: "Ratings" },
  { id: "universe", label: "Universe" }, { id: "bonds", label: "Bonds" }, { id: "decide", label: "Decide" }, { id: "curve", label: "Curve" },
  ...(window.Sovereign?.live?.() ? [{ id: "sovereign", label: "Sovereign" }] : []),
  { id: "about", label: "About" },
];
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const $ = (s, r = document) => r.querySelector(s);
const main = $("#main");
const isNum = v => typeof v === "number" && Number.isFinite(v);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const NA = '<span class="na">—</span>';
const debounce = (fn, ms) => { let h; return (...a) => { clearTimeout(h); h = setTimeout(() => fn(...a), ms); }; };
const shiftDate = (iso, days) => new Date(Date.parse(iso + "T00:00:00Z") + days * 864e5).toISOString().slice(0, 10);

/* ---------------------------------------------------------------- rating scale
   10 per notch: 750 AAA … 660 BBB- (last investment grade) … 500 NR. bonds.json ships the same maps and
   overrides these once loaded. */
const CODES = [750, 740, 730, 720, 710, 700, 690, 680, 670, 660, 650, 640, 630, 620, 610, 600, 590, 580, 570, 560, 550, 540, 530, 500];
let SP_L = { 750: "AAA", 740: "AA+", 730: "AA", 720: "AA-", 710: "A+", 700: "A", 690: "A-", 680: "BBB+", 670: "BBB", 660: "BBB-",
  650: "BB+", 640: "BB", 630: "BB-", 620: "B+", 610: "B", 600: "B-", 590: "CCC+", 580: "CCC", 570: "CCC-", 560: "CC", 550: "C", 540: "SD", 530: "D", 500: "NR" };
let MD_L = { 750: "Aaa", 740: "Aa1", 730: "Aa2", 720: "Aa3", 710: "A1", 700: "A2", 690: "A3", 680: "Baa1", 670: "Baa2", 660: "Baa3",
  650: "Ba1", 640: "Ba2", 630: "Ba3", 620: "B1", 610: "B2", 600: "B3", 590: "Caa1", 580: "Caa2", 570: "Caa3", 560: "Ca", 550: "C", 540: "C", 530: "D", 500: "NR" };
const AGENCY = { snp: "S&P", moodys: "Moody's", fitch: "Fitch" };
const spLabel = c => c == null ? null : (SP_L[c] ?? String(c));
const mdLabel = c => c == null ? null : (MD_L[c] ?? String(c));
const AG_ORDER = ["snp", "moodys", "fitch"];
// one line per agency on the history chart: three far-apart hues (blue / green / orange) plus a dash pattern
// each, so the lines stay apart even where they overlap or for colour-blind readers
const AG_COLOR = { snp: PAL.blue, moodys: PAL.green, fitch: PAL.orange };
const AG_DASH = { snp: "", moodys: "6 3", fitch: "2 3" };
const agLabel = (ag, c) => ag === "moodys" ? mdLabel(c) : spLabel(c);              // Moody's spells the same code Baa2, S&P and Fitch BBB
const agTag = ag => AGENCY[ag] ? `<span class="ag">${esc(AGENCY[ag])}</span>` : "";
/* Colour bucket of a rating: from the code when we have it, else parsed from the label (boards carry labels only). */
function bucket(code, label) {
  if (isNum(code)) return code >= 720 ? "aaa" : code >= 690 ? "a" : code === 660 ? "bbb last" : code >= 660 ? "bbb" : code >= 630 ? "bb" : code >= 600 ? "b" : code >= 550 ? "ccc" : code > 500 ? "d" : "nr";
  const l = String(label || "").toUpperCase();
  if (!l || l === "NR") return "nr";
  if (/^AA/.test(l)) return "aaa";
  if (/^A/.test(l)) return "a";
  if (/^(BBB-|BAA3)$/.test(l)) return "bbb last";
  if (/^(BBB|BAA)/.test(l)) return "bbb";
  if (/^(BB|BA)/.test(l)) return "bb";
  if (/^B/.test(l)) return "b";
  return "ccc";
}
const BAND_TIP = { aaa: "investment grade — very strong (AAA to AA-)", a: "investment grade — strong (A+ to A-)", bbb: "investment grade — adequate (BBB+ to BBB)",
  "bbb last": "investment grade — LAST notch before junk (BBB-/Baa3); one downgrade makes a fallen angel", bb: "high yield (junk) — speculative (BB+ to BB-)",
  b: "high yield — fragile (B+ to B-)", ccc: "distressed — default is a live possibility (CCC+ and below)", d: "in default (SD/D)", nr: "not rated" };
function chipTitle(code, label) {
  const b = bucket(code, label), l = label ?? spLabel(code);
  return `${l}${isNum(code) ? ` (code ${code})` : ""}: ${BAND_TIP[b] || ""}`;
}
function chip(label, code, title, big) {
  if (label == null && code == null) return NA;
  return `<span class="rc ${bucket(code, label)}${big ? " big" : ""}" title="${esc(title || chipTitle(code, label))}">${esc(label ?? spLabel(code))}</span>`;
}
/* Row colour code: a 3px left bar by the row's rating band (official rating for issuers/bonds, the rating after
   the move for actions). Text and chips carry the number; the bar is only a scan aid, never a coloured cell. */
function bandCls(r) {
  const code = isNum(r.official) ? r.official : isNum(r.to) ? r.to : null;
  const label = r.official_l ?? r.to_l ?? null;
  if (code == null && label == null) return "";
  return "band " + bucket(code, label);
}
const agencyTitle = r => `S&P ${r.snp_l ?? "—"} · Moody's ${r.moodys_l ?? "—"} · Fitch ${r.fitch_l ?? "—"}`;

/* ---------------------------------------------------------------- formatting (spec §Formatting) */
const num = (v, dp = 0) => v.toLocaleString("en-US", { minimumFractionDigits: dp, maximumFractionDigits: dp });
const f = {
  bp: v => isNum(v) ? num(v, 0) : NA,
  yld: v => isNum(v) ? num(v, 2) + "%" : NA,
  px: v => isNum(v) ? num(v, 2) : NA,
  n1: v => isNum(v) ? num(v, 1) : NA,
  int: v => isNum(v) ? num(v, 0) : NA,
  n3: v => isNum(v) ? num(v, 3) : NA,
  usd: v => isNum(v) ? (Math.abs(v) >= 1e6 ? "$" + num(v / 1e6, 1) + "M" : Math.abs(v) >= 1e3 ? "$" + num(v / 1e3, 0) + "K" : "$" + num(v, 0)) : NA,   // DV01 $/bp: $12K … $4.2M
  cpn: v => isNum(v) ? v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 3 }) + "%" : NA,
  money: v => isNum(v) ? (Math.abs(v) >= 1e9 ? "$" + num(v / 1e9, 1) + "B" : "$" + num(v / 1e6, 0) + "M") : NA,
  bn: v => isNum(v) ? num(v / 1e9, 1) : NA,                                  // "$B" columns
  mn: v => isNum(v) ? num(v / 1e6, Math.abs(v) < 1e7 ? 1 : 0) : NA,          // "$M" columns
  date: v => v ? esc(String(v).slice(0, 10)) : NA,
};
/* Signed numbers are tinted text only — never whole cells (owner rule). */
function signed(v, dp = 1, unit = "%") {
  if (!isNum(v)) return NA;
  const c = v > 0 ? "pos" : v < 0 ? "neg" : "zero";
  return `<span class="${c}">${v > 0 ? "+" : v < 0 ? "−" : ""}${num(Math.abs(v), dp)}${unit}</span>`;
}
/* gap = official − implied notches: +2 means the market prices it two notches WORSE than the agencies. */
function gapGlyph(g) {
  if (!isNum(g)) return NA;
  if (g === 0) return '<span class="gap eq" title="market and agencies agree">=</span>';
  const n = Math.abs(g), s = n > 1 ? "es" : "";
  return g > 0 ? `<span class="gap neg" title="market prices it ${n} notch${s} harsher than the official rating">▼${n}</span>`
    : `<span class="gap pos" title="market prices it ${n} notch${s} kinder than the official rating">▲${n}</span>`;
}
/* "≈" marks a spread the pipeline worked out itself (build.py spread_check): YTW − the government curve of the bond's price date,
   where TradingView has no g-spread or its figure is more than 75 bp off. */
function gsCell(v, src, tv) {
  if (!isNum(v)) return NA;
  return f.bp(v) + (src === "own" ? `<span class="approx" title="YTW − the government curve of the bond's currency on its price date${isNum(tv) ? ` (TradingView's own figure: ${num(tv, 0)} bp)` : ""}">≈</span>` : "");
}
const shortName = n => String(n || "").replace(/,?\s+(Inc\.?|Corp\.?|Corporation|Co\.?|Company|LLC|L\.P\.|LP|plc|PLC|Ltd\.?|Limited|N\.V\.|S\.A\.|AG|SE|Holdings?|Group)\.?$/i, "");
const wordsN = n => ({ 1: "one", 2: "two", 3: "three", 4: "four", 5: "five" }[n] || String(n));

/* ---------------------------------------------------------------- data + caches */
const D = { home: null, issuers: null, curve: null, status: null, histIndex: null, bonds: null, actions: null, actionsJoined: [], hist: new Map(), us10y: undefined };
const ISS = { byT: new Map(), sectors: [], search: [] };
const ACT = { byFam: new Map() };
const P = {};                                             // in-flight / settled promises by key
async function getJSON(name) {
  try {
    const r = await fetch(DATA + name);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return await r.json();
  } catch (e) { console.warn("load failed:", name, e.message); return null; }
}
const once = (key, fn) => (P[key] ??= fn());
const ensureActions = () => once("actions", async () => { D.actions = await getJSON("actions.json"); indexActions(); return D.actions; });
const ensureExt = () => once("ext", async () => { const e = await getJSON("peers_ext.json"); D.ext = e?.rows || {}; D.extMeta = e?.meta || null; return D.ext; });
const ensureBonds = () => once("bonds", async () => { const b = await getJSON("bonds.json"); if (b) indexBonds(b); return D.bonds; });
const getHist = t => once("hist:" + t, () => getJSON(`hist/${t.replace(/\//g, "__")}.json`));
const getUs10y = () => once("us10y", () => getJSON("hist/_us10y.json"));
const asOf = () => D.home?.meta?.as_of || D.issuers?.meta?.as_of || D.status?.as_of || new Date().toISOString().slice(0, 10);
const isListed = r => r.listed != null ? !!r.listed : r.stock != null;
/* Old price: from more than five days before the newest session (bonds.json meta.old_before, pipeline/day_curves.py). Its yield and
   spread belong to that day, so it is tagged instead of passed off as today's. */
const pxDay = r => D.bonds.C.px_date != null ? String(r[D.bonds.C.px_date] || "").slice(0, 10) : "";
const isOldPx = r => { const d = pxDay(r), b = D.bonds.meta?.old_before; return !!d && !!b && d < b; };
const dayText = iso => { const [y, m, d] = iso.split("-"); return `${+d} ${MON[m - 1]}${y === asOf().slice(0, 4) ? "" : " " + y}`; };
const oldTag = r => isOldPx(r) ? ` <span class="fl old" title="Last price is from ${dayText(pxDay(r))}, not the latest session. The spread compares it with that day's government curve.">old price · ${dayText(pxDay(r))}</span>` : "";

function indexIssuers() {
  const rows = D.issuers?.rows || [];
  ISS.byT = new Map(rows.map(r => [r.t, r]));
  ISS.sectors = sectorGroups(rows);                        // cockpit axis first, then TradingView sectors of families outside the cockpit
  ISS.search = rows.map(r => ({
    r, t: r.t.toLowerCase(), name: (r.name || "").toLowerCase(), stk: (r.stock?.sym || "").split(":").pop().toLowerCase(),
    subs: (r.subs || []).map(s => s.name), subsl: (r.subs || []).map(s => (s.name || "").toLowerCase()),
  }));
}
/* bonds.json is columnar: keep rows as arrays (memory) and address columns through C by name, so a column
   added by the pipeline (secured, gs_src…) is picked up without touching the table code. */
function indexBonds(b) {
  const C = {}; b.cols.forEach((c, i) => { C[c] = i; });
  const byFam = new Map(), fk = C.fam ?? C.prefix;
  for (const r of b.rows) { const k = r[fk]; if (!byFam.has(k)) byFam.set(k, []); byFam.get(k).push(r); }
  if (b.rating_sp) SP_L = Object.fromEntries(Object.entries(b.rating_sp).map(([k, v]) => [+k, v]));
  if (b.rating_moodys) MD_L = Object.fromEntries(Object.entries(b.rating_moodys).map(([k, v]) => [+k, v]));
  D.bonds = { meta: b.meta, cols: b.cols, C, rows: b.rows, byFam };
}
/* Actions joined to their family row once, so the Ratings table and the issuer page never re-join. */
function indexActions() {
  const rows = D.actions?.rows || [];
  D.actionsJoined = rows.map(a => {
    const t = a.fam ?? a.prefix, iss = ISS.byT.get(t), s = iss?.stock;
    return { ...a, t, agency: a.agency || "snp", name: iss?.name, listed: iss ? isListed(iss) : false, st_chg: s?.chg, st_m1: s?.m1, st_y1: s?.y1,
      official: iss?.official, official_l: iss?.official_l, snp_l: iss?.snp_l, moodys_l: iss?.moodys_l, fitch_l: iss?.fitch_l,
      implied: iss?.implied, implied_l: iss?.implied_l, gs_w: iss?.gs_w, out: iss?.out,
      sector_ck: iss?.sector_ck, sector: iss?.sector, industry: iss?.industry, market_ck: iss?.market_ck, mcap: s?.mcap,
      hay: `${t} ${a.issuer || ""} ${iss?.name || ""}`.toLowerCase() };
  });
  ACT.byFam = new Map();
  for (const a of D.actionsJoined) { if (!ACT.byFam.has(a.t)) ACT.byFam.set(a.t, []); ACT.byFam.get(a.t).push(a); }
  for (const v of ACT.byFam.values()) v.sort((x, y) => x.date < y.date ? -1 : x.date > y.date ? 1 : 0);
}

/* ---------------------------------------------------------------- tooltips (2026-09-23)
   Nearly every header, chip, cell and tile on this dashboard carries a definition, and they were all native
   `title=` attributes: the browser waits about a second before showing one, renders it in an unstyled OS bubble
   and truncates long text — which made the definitions effectively unreadable in normal use. One delegated
   panel replaces the lot. The first hover moves an element's title into `data-tip` (so the OS bubble can never
   fire again for it) and the panel appears after TIP_DELAY ms, clamped inside the viewport and flipped below
   the element when there is no room above. Keyboard focus shows it too; scroll, click and leaving hide it.
   Re-rendered tables arrive with fresh `title` attributes and are adopted on their first hover. */
const TIP_DELAY = 90;                                   // long enough not to flicker while crossing a row, short enough to feel instant
let tipEl = null, tipTimer = null, tipOwner = null;
function tipNode() {
  if (!tipEl) { tipEl = document.createElement("div"); tipEl.id = "tip"; tipEl.setAttribute("role", "tooltip"); document.body.appendChild(tipEl); }
  return tipEl;
}
function showTip(el) {
  const txt = el.dataset.tip;
  if (!txt || !el.isConnected) return;
  const t = tipNode();
  t.textContent = txt;
  t.style.left = "0px"; t.style.top = "0px"; t.classList.add("on");
  const r = el.getBoundingClientRect(), b = t.getBoundingClientRect(), pad = 8;
  const left = Math.min(Math.max(pad, r.left + r.width / 2 - b.width / 2), Math.max(pad, innerWidth - b.width - pad));
  let top = r.top - b.height - 6;
  if (top < pad) top = Math.min(r.bottom + 6, innerHeight - b.height - pad);
  t.style.left = Math.round(left) + "px"; t.style.top = Math.round(top) + "px";
  tipOwner = el;
}
function hideTip() { clearTimeout(tipTimer); tipOwner = null; if (tipEl) tipEl.classList.remove("on"); }
function armTip(el) {
  if (el.title) { el.dataset.tip = el.title; el.removeAttribute("title"); }    // adopt it, and silence the OS bubble
  if (!el.dataset.tip) return;
  clearTimeout(tipTimer);
  tipTimer = setTimeout(() => showTip(el), TIP_DELAY);
}
function onTipHover(e) {
  const el = e.target.closest?.("[title],[data-tip]");
  if (el && el === tipOwner) return;                                           // moving within the same element
  hideTip();
  if (el) armTip(el);
}
document.addEventListener("mouseover", onTipHover);
document.addEventListener("focusin", onTipHover);
document.addEventListener("focusout", hideTip);
document.addEventListener("mousedown", hideTip, true);
document.addEventListener("keydown", e => { if (e.key === "Escape") hideTip(); });
window.addEventListener("scroll", hideTip, true);
window.addEventListener("blur", hideTip);

/* ---------------------------------------------------------------- theme + persisted toggles */
const THEMES = ["auto", "light", "dark"], ICON = { auto: "◐", light: "☀", dark: "☾" };
function readTheme() { try { const t = localStorage.getItem("bonds-theme"); return THEMES.includes(t) ? t : "auto"; } catch { return "auto"; } }
function applyTheme(t) {
  if (t === "auto") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = t;
  try { localStorage.setItem("bonds-theme", t); } catch { /* private window */ }
  $("#themeIcon").textContent = ICON[t]; $("#themeLabel").textContent = t;
}
let LISTED = (() => { try { const v = localStorage.getItem("bonds-listed"); return v == null ? true : v === "1"; } catch { return true; } })();
function setListed(v) { LISTED = !!v; try { localStorage.setItem("bonds-listed", LISTED ? "1" : "0"); } catch { /* ignore */ } }
/* Issuer page section (2026-09-23): Overview · Peers · Bonds under the header + stock strip. The hash decides what is
   shown (#issuer=T = Overview, so the cockpit's link always lands there; &sec=peers|bonds deep-links a section) and
   the last section shown is remembered so in-app navigation to another issuer keeps it. */
const ISECS = ["overview", "peers", "bonds"];
let ISEC = (() => { try { const v = localStorage.getItem("bonds-isec"); return ISECS.includes(v) ? v : "overview"; } catch { return "overview"; } })();
function setISec(v) { ISEC = ISECS.includes(v) ? v : "overview"; try { localStorage.setItem("bonds-isec", ISEC); } catch { /* private window */ } }
const issuerHash = t => "#issuer=" + encodeURIComponent(t) + (ISEC === "overview" ? "" : "&sec=" + ISEC);

/* ---------------------------------------------------------------- header: badges + typeahead */
function paintBadges() {
  const m = D.home?.meta || D.issuers?.meta || {}, a = m.as_of || D.status?.as_of, b = $("#asofBadge");
  if (a) {
    const age = Math.round((Date.now() - Date.parse(a + "T00:00:00Z")) / 864e5);
    b.textContent = `as of ${a} (TRACE session)`; b.title = `${age} day${age === 1 ? "" : "s"} old`;
    b.classList.toggle("warn", age > 3);
  } else { b.textContent = "no data"; b.classList.add("warn"); }
  const g = m.generated || D.status?.generated, d = g ? new Date(g) : null;
  $("#builtBadge").textContent = d && !isNaN(d) ? "built " + d.toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "";
  if (D.status) $("#builtBadge").title = `${num(D.status.bonds || 0)} bonds · ${num(D.status.issuers || 0)} families · ${num(D.status.actions || 0)} actions · ${D.status.secs ?? "?"}s build`;
}
/* Ranked substring search over ticker, stock ticker, family name and sub-issuer names. */
function searchIssuers(q, n = 12) {
  q = q.trim().toLowerCase();
  if (!q) return [];
  const out = [];
  for (const s of ISS.search) {
    let sc, sub = null;
    if (s.t === q || s.stk === q) sc = 0;
    else if (s.t.startsWith(q) || s.stk.startsWith(q)) sc = 1;
    else if (s.name.startsWith(q)) sc = 2;
    else if (s.name.includes(" " + q)) sc = 3;
    else if (s.name.includes(q)) sc = 4;
    else { const i = s.subsl.findIndex(x => x.includes(q)); if (i < 0) continue; sc = 5; sub = s.subs[i]; }
    out.push({ sc, r: s.r, sub });
  }
  return out.sort((a, b) => a.sc - b.sc || (b.r.out || 0) - (a.r.out || 0)).slice(0, n);
}
function wireSearch(input, list) {
  let items = [], act = -1;
  const close = () => { list.classList.remove("open"); act = -1; };
  const pick = t => { close(); input.value = ""; input.blur(); go(issuerHash(t)); };
  const open = q => {
    items = searchIssuers(q); act = items.length ? 0 : -1;
    list.innerHTML = items.length ? items.map((it, i) => `<button data-t="${esc(it.r.t)}" class="${i === act ? "act" : ""}"><span class="tk">${esc(it.r.t)}</span><span class="nm">${esc(it.r.name)}</span>${it.sub ? `<span class="sb">${esc(it.sub)}</span>` : ""}${it.r.stock ? `<span class="sb">${esc(it.r.stock.sym)}</span>` : ""}${chip(it.r.official_l, it.r.official)}</button>`).join("")
      : '<div class="none">no issuer family matches</div>';
    list.classList.add("open");
  };
  input.addEventListener("input", debounce(() => { const q = input.value.trim(); q ? open(q) : close(); }, 120));
  input.addEventListener("focus", () => { if (input.value.trim()) open(input.value.trim()); });
  input.addEventListener("blur", () => setTimeout(close, 150));
  input.addEventListener("keydown", e => {
    if (e.key === "Escape") { close(); input.blur(); return; }
    if (!list.classList.contains("open")) { if (e.key === "Enter" && input.value.trim()) open(input.value.trim()); return; }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!items.length) return;
      act = (act + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
      [...list.children].forEach((c, i) => c.classList.toggle("act", i === act));
      list.children[act]?.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter" || e.key === "Return" || e.keyCode === 13) { e.preventDefault(); const it = items[act] || items[0]; if (it) pick(it.r.t); }
  });
  list.addEventListener("mousedown", e => { const b = e.target.closest("button[data-t]"); if (b) { e.preventDefault(); pick(b.dataset.t); } });
}

/* ---------------------------------------------------------------- router */
let ROUTE = { tab: "home" }, lastIssuer = null, prevKey = null;
function parseHash() {
  const p = new URLSearchParams(location.hash.replace(/^#/, ""));
  const r = { tab: p.get("tab") || "home", sec: p.get("sec") || null }, t = p.get("issuer");
  if (t) { r.tab = "issuer"; r.t = t.toUpperCase(); r.sec = ISECS.includes(r.sec) ? r.sec : null; }   // null = Overview
  if (!TABS.some(x => x.id === r.tab)) r.tab = "home";
  return r;
}
function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }
function route() {
  ROUTE = parseHash();
  if (ROUTE.tab === "issuer" && !ROUTE.t && lastIssuer) ROUTE.t = lastIssuer;
  renderNav(); render();
}
function renderNav() {
  $("#nav").innerHTML = TABS.map(t => `<button data-tab="${t.id}" class="${ROUTE.tab === t.id ? "on" : ""}">${t.label}${t.id === "issuer" && lastIssuer ? `<span class="nb">${esc(lastIssuer)}</span>` : ""}</button>`).join("");
}
const RENDER = { home: renderHome, invest: renderInvest, issuer: renderIssuer, ratings: renderRatings, universe: renderUniverse, bonds: renderBonds, decide: renderDecide, curve: renderCurve, sovereign: renderSovereign, about: renderAbout };
function renderDecide() { if (!window.BondDecision?.mount?.(main, ROUTE, { ensureBonds, curve: D.curve, spLabel: c => SP_L[c] })) main.innerHTML = '<div class="empty pad">Decide view not available.</div>'; }   // web/decision.js (bond decision view)
function renderInvest() { if (!window.Invest?.mount?.(main, ROUTE, { tableHTML, TBL, cfBar, applyCF, sortRows })) main.innerHTML = '<div class="empty pad">Invest tab not available.</div>'; }   // web/invest.js (localhost-first ship switch)
function renderSovereign() { if (!window.Sovereign?.mount?.(main, ROUTE, { tableHTML, TBL, cfBar, applyCF, sortRows })) main.innerHTML = '<div class="empty pad">Sovereign tab not available.</div>'; }   // web/sovereign.js (localhost-first ship switch)
function render() {
  const key = ROUTE.tab + "/" + (ROUTE.t || "");
  if (key !== prevKey) window.scrollTo(0, 0);
  prevKey = key; FCTX = null;
  main.innerHTML = "";
  RENDER[ROUTE.tab]();
  fitWraps();
  if (ROUTE.sec && ROUTE.tab !== "issuer") document.getElementById(ROUTE.sec)?.scrollIntoView({ block: "start" });   // on Issuer, sec picks the section
}

/* Size every screener table ([data-tbl]: universe, bonds, ratings, issuer bonds) to the space left in the
   viewport: below its own top edge, above the "show more" button and the footer. A table that sits far down a
   long page (the issuer bond table) gets the height it will have once scrolled under the sticky header. */
function fitWraps() {
  const fh = document.getElementById("foot")?.offsetHeight || 0, hh = document.querySelector("header")?.offsetHeight || 0;
  for (const w of document.querySelectorAll("main .wrap[data-tbl]:not([data-fit])")) {
    w.dataset.fit = "1";                                   // once per element; re-renders create fresh elements
    const top = w.getBoundingClientRect().top + window.scrollY;
    const more = w.parentElement?.querySelector("button.more");
    const reserve = (more ? more.offsetHeight + 10 : 0) + fh + 16;
    const h = top > window.innerHeight * 0.6 ? window.innerHeight - hh - reserve - 12 : window.innerHeight - top - reserve;
    w.style.maxHeight = Math.max(260, Math.round(h)) + "px";
  }
  // second pass: whatever card padding / margins were not in the reserve show up as a small page overflow;
  // take it off the screener tables so a screener tab never needs a page scrollbar (long issuer pages are left alone)
  const over = document.documentElement.scrollHeight - window.innerHeight;
  if (over > 0 && over < 200 && window.scrollY === 0) {
    for (const w of document.querySelectorAll("main .wrap[data-fit]")) {
      if (w.getBoundingClientRect().top <= window.innerHeight * 0.6) w.style.maxHeight = Math.max(260, parseInt(w.style.maxHeight, 10) - over - 2) + "px";
    }
  }
}

/* ---------------------------------------------------------------- tables
   Column def: {k sort key, h header, f(row)→html, s(row)→sort value (default row[k]), l left-aligned, tip}.
   TBL[id] keeps sort + paging state per table so header clicks and "show more" re-render only that table. */
const TBL = {};
function tableHTML(cols, rows, o = {}) {
  const st = o.sort, sortable = o.sortable !== false, key = o.rowKey || (r => r.t);
  /* A column carrying `gate` opens a band: a coloured rule down the table and a small tag above the header, the
     cockpit's convention. Borders, never fills — the cells already carry rating colour, and a second colour
     system on the same pixels would make it ambiguous. The ▾ opens this column's filter (registered tables only). */
  const ths = cols.map(c => {
    const on = st && st.k === c.k, second = st && st.k2 === c.k && st.k2 !== st.k, filt = o.id && TBL[o.id]?.cf?.[c.k];
    const cls = [c.l ? "l" : "", c.g ? "g" : "", sortable ? "" : "nosort", on || second ? "on" : "", c.gate ? `gate-start gate-${c.gate}` : ""].filter(Boolean).join(" ");
    const tag = c.gate ? `<span class="gate-tag"${c.gateTip ? ` title="${esc(c.gateTip)}"` : ""}>${esc(c.gateLabel || c.gate)}</span>` : "";
    const fun = o.id && sortable ? `<span class="cfilter${filt ? " on" : ""}" data-cf="${esc(o.id)}" data-cfk="${esc(c.k)}" title="Filter this column — tick values to keep, or set a min/max">▾</span>` : "";
    return `<th data-k="${c.k}" class="${cls}"${tipFor(c) ? ` title="${esc(tipFor(c))}"` : ""}>${tag}${c.h}${on ? (st.dir < 0 ? " ↓" : " ↑") : second ? `<span class="s2" title="tie-breaker under ${esc(cols.find(x => x.k === st.k)?.h || "the current sort")}">${st.dir2 < 0 ? " ↓" : " ↑"}</span>` : ""}${fun}</th>`;
  }).join("")
    + '<th class="fill nosort" aria-hidden="true"></th>';                                   // spare width lands here, not in the Issuer column
  let body = "";
  for (const r of rows) {
    const k = key(r), cls = [o.rowCls ? o.rowCls(r) : "", o.noBand ? "" : bandCls(r)].filter(Boolean).join(" ");
    body += `<tr${k ? ` data-t="${esc(k)}"` : ""}${cls ? ` class="${cls}"` : ""}>`;
    for (const c of cols) {
      const cls = [c.l ? "l" : "", c.l && c.g ? "g" : "", c.gate ? `gate-start gate-${c.gate}` : ""].filter(Boolean).join(" ");
      body += `<td${cls ? ` class="${cls}"` : ""}>${c.f(r)}</td>`;
    }
    body += '<td class="fill"></td></tr>';
  }
  const banded = cols.some(c => c.gate) ? " bands" : "";
  return `<div class="wrap${banded}"${o.id ? ` data-tbl="${o.id}"` : ""}><table class="${banded.trim()}"><thead><tr>${ths}</tr></thead><tbody>${body}</tbody></table></div>`;
}
/* ---------------------------------------------------------------- column filters (2026-09-23)
   The cockpit's header-funnel pattern, ported: every sortable header carries a ▾; clicking it opens a popover
   with the column's distinct values and a live count against each (categorical), or min/max boxes (numeric,
   accepting 1B / 500M / 2.5k). Filters AND across columns and OR within one column's tick list, exactly as on
   Markets, so "Financials + rated A− or A + spread over 100 bp" is three clicks. State lives per registered
   table in TBL[id].cf and is session-only, like the cockpit's.
   A column's value is read through its sort accessor when it has one, so a filter works on whatever the cell
   actually shows rather than on a raw field — which is what makes this generic across every table here. */
const colValue = (c, r) => c.fv ? c.fv(r) : c.s ? c.s(r) : r[c.k];
const cfKey = v => v == null || v === "" ? "—" : String(v);
function colFilterPass(cols, r, cf) {
  for (const k in cf) {
    const c = cols.find(x => x.k === k); if (!c) continue;
    const v = colValue(c, r), spec = cf[k];
    if (spec.type === "set") { if (!spec.values.has(cfKey(v))) return false; }
    else { if (!isNum(v)) return false; if (spec.min != null && v < spec.min) return false; if (spec.max != null && v > spec.max) return false; }
  }
  return true;
}
/* Rows a table should draw: its own filters applied. Pinned rows (the issuer whose page you are on) never drop out. */
function applyCF(T, rows, pin) {
  const cf = T?.cf;
  if (!cf || !Object.keys(cf).length) return rows;
  return rows.filter(r => (pin && pin(r)) || colFilterPass(T.cols, r, cf));
}
const cfCount = T => Object.keys(T?.cf || {}).length;
/* "1.5B", "500m", "2,5k", "-20" → a number. Anything unparseable is treated as no bound. */
function parseScaled(t) {
  const s = String(t || "").trim().replace(/,/g, "");
  if (!s) return null;
  const m = s.match(/^(-?\d*\.?\d+)\s*([kmbt])?$/i);
  if (!m) return null;
  const mult = { k: 1e3, m: 1e6, b: 1e9, t: 1e12 }[(m[2] || "").toLowerCase()] || 1;
  return parseFloat(m[1]) * mult;
}
let cmEl = null, cmOwner = null;
const closeCM = () => { if (cmEl) cmEl.remove(); cmEl = null; cmOwner = null; };
function openCM(th, tblId, key) {
  const T = TBL[tblId], c = T?.cols.find(x => x.k === key);
  if (!T || !c) return;
  const owner = tblId + ":" + key;
  if (cmOwner === owner) { closeCM(); return; }                       // same funnel re-clicked = close
  closeCM();
  T.cf ??= {};
  const rows = T.rowsAll ? T.rowsAll() : [];
  const cur = T.cf[key];
  /* Counts are faceted — every OTHER filter applied, this column's own excluded — so the numbers track the
     selection you already made instead of pretending the table is unfiltered. */
  const others = { ...T.cf }; delete others[key];
  const vis = rows.filter(r => colFilterPass(T.cols, r, others));
  const counts = new Map();
  for (const r of vis) { const k = cfKey(colValue(c, r)); counts.set(k, (counts.get(k) || 0) + 1); }
  const values = new Set(rows.map(r => cfKey(colValue(c, r))));
  const nums = rows.map(r => colValue(c, r)).filter(isNum);
  const asRange = nums.length > 0 && values.size > 18;
  const st = T.sort || {}, isPrimary = st.k === key, isSecondary = st.k2 === key;
  const primaryCol = T.cols.find(x => x.k === st.k);
  const sortBtn = (d, lbl, cls, attr) => `<button class="cm-sort-btn${cls}${(cls ? st.k2 === key && (st.dir2 || -1) === d : isPrimary && st.dir === d) ? " active" : ""}" ${attr}="${d}">${d < 0 ? "↓ " : "↑ "}${lbl}</button>`;
  let html = `<div class="cm-title">${esc(c.h)}<button class="cm-x" title="close">✕</button></div>`
    + `<div class="cm-sort">${sortBtn(-1, "Sort desc", "", "data-dir")}${sortBtn(1, "Sort asc", "", "data-dir")}</div>`;
  if (isPrimary) {
    const c2 = T.cols.find(x => x.k === st.k2);
    html += `<div class="cm-sub">Sorting by this column first${c2 && st.k2 !== key ? ` · then <b>${esc(c2.h)}</b>` : ""}.</div>`;
  } else {
    html += `<div class="cm-sort">${sortBtn(-1, "Then desc", " cm-sort2-btn", "data-dir2")}${sortBtn(1, "Then asc", " cm-sort2-btn", "data-dir2")}</div>`
      + `<div class="cm-sub">“Then” is a tie-breaker under <b>${esc(primaryCol ? primaryCol.h : "the current sort")}</b> — it reorders only the rows that column ties on. That does real work under a rating, sector, market or Gap, where hundreds of rows share a value, and almost nothing under a spread, price or yield, where exact ties barely happen.`
      + (isSecondary ? ` <button class="cm-sort2-clear">Clear “then by”</button>` : "") + `</div>`;
  }
  if (asRange) {
    const lo = Math.min(...nums), hi = Math.max(...nums);
    html += `<div class="cm-sub">${vis.length ? `range in view ${num(lo, 2)} … ${num(hi, 2)}` : "nothing in view"} · k / m / b suffixes work</div>
      <div class="cm-range"><input type="text" class="cm-min" placeholder="min" value="${cur?.min != null ? cur.min : ""}">
      <span>…</span><input type="text" class="cm-max" placeholder="max" value="${cur?.max != null ? cur.max : ""}"></div>`;
  } else {
    const entries = [...values].map(v => [v, counts.get(v) || 0]).sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0]))).slice(0, 120);
    html += `<div class="cm-sub">${entries.length} value${entries.length === 1 ? "" : "s"} · tick to keep</div><div class="cm-list">` + entries.map(([v, n]) =>
      `<label class="cm-item${n ? "" : " empty"}"><input type="checkbox" value="${esc(v)}"${cur?.type === "set" && cur.values.has(v) ? " checked" : ""}><span>${esc(v)}</span><b>${num(n, 0)}</b></label>`).join("") + "</div>";
  }
  html += `<div class="cm-foot"><button class="cm-clear">Clear</button>${asRange ? "" : '<button class="cm-all">All</button>'}</div>`;
  cmEl = document.createElement("div"); cmEl.id = "colmenu"; cmEl.innerHTML = html;
  document.body.appendChild(cmEl); cmOwner = owner;
  const r = th.getBoundingClientRect(), b = cmEl.getBoundingClientRect(), pad = 8;
  cmEl.style.left = Math.round(Math.min(Math.max(pad, r.left), Math.max(pad, innerWidth - b.width - pad))) + "px";
  cmEl.style.top = Math.round(r.bottom + 4 + b.height > innerHeight - pad ? Math.max(pad, r.top - b.height - 4) : r.bottom + 4) + "px";
  const commit = () => { T.shown = T.step || T.shown; T.rerender(); };
  const resort = next => { T.sort = next; closeCM(); if (T.step) T.shown = T.step; T.rerender(); };
  cmEl.querySelectorAll(".cm-sort-btn[data-dir]").forEach(b => b.onclick = () => {
    const keep = st.k2 && st.k2 !== key ? { k2: st.k2, dir2: st.dir2 } : {};      // a column cannot hold both slots
    resort({ k: key, dir: +b.dataset.dir, ...keep });
  });
  cmEl.querySelectorAll(".cm-sort2-btn[data-dir2]").forEach(b => b.onclick = () => resort({ k: st.k, dir: st.dir, k2: key, dir2: +b.dataset.dir2 }));
  const clr2 = cmEl.querySelector(".cm-sort2-clear");
  if (clr2) clr2.onclick = () => resort({ k: st.k, dir: st.dir });
  cmEl.querySelector(".cm-x").onclick = closeCM;
  cmEl.querySelector(".cm-clear").onclick = () => { delete T.cf[key]; closeCM(); commit(); };
  const all = cmEl.querySelector(".cm-all");
  if (all) all.onclick = () => { cmEl.querySelectorAll(".cm-item input").forEach(i => { i.checked = true; }); cmEl.querySelector(".cm-item input")?.dispatchEvent(new Event("change", { bubbles: true })); };
  cmEl.querySelectorAll(".cm-item input").forEach(cb => cb.addEventListener("change", () => {
    const sel = new Set([...cmEl.querySelectorAll(".cm-item input:checked")].map(i => i.value));
    if (sel.size) T.cf[key] = { type: "set", values: sel }; else delete T.cf[key];
    commit();
  }));
  const rng = debounce(() => {
    const mn = parseScaled(cmEl.querySelector(".cm-min").value), mx = parseScaled(cmEl.querySelector(".cm-max").value);
    if (mn == null && mx == null) delete T.cf[key]; else T.cf[key] = { type: "range", min: mn, max: mx };
    commit();
  }, 300);
  cmEl.querySelectorAll(".cm-range input").forEach(i => i.addEventListener("input", rng));
}
/* One line above a filtered table naming what is on, each removable; the header funnel lights up too. */
function cfBar(tblId) {
  const T = TBL[tblId], cf = T?.cf;
  if (!cf || !Object.keys(cf).length) return "";
  const pill = k => {
    const c = T.cols.find(x => x.k === k), spec = cf[k];
    const what = spec.type === "set"
      ? (spec.values.size > 3 ? `${spec.values.size} values` : [...spec.values].join(", "))
      : [spec.min != null ? `≥ ${num(spec.min, 2)}` : "", spec.max != null ? `≤ ${num(spec.max, 2)}` : ""].filter(Boolean).join(" ");
    return `<button class="cfpill" data-cfdrop="${esc(tblId)}" data-cfk="${esc(k)}" title="remove this filter"><b>${esc(c?.h || k)}</b> ${esc(what)} <span>✕</span></button>`;
  };
  return `<div class="cfbar">${Object.keys(cf).map(pill).join("")}<button class="cfpill clr" data-cfclear="${esc(tblId)}">clear all</button></div>`;
}
document.addEventListener("mousedown", e => { if (cmEl && !e.target.closest("#colmenu") && !e.target.closest(".cfilter")) closeCM(); });
window.addEventListener("resize", closeCM);

/* Two-key sort (2026-09-23): `sort` is {k, dir, k2, dir2}. The second key decides ONLY the rows the first key
   ties on — standard ORDER BY semantics — which is what makes it worth having here, because half the columns on
   this dashboard are rating chips, sectors and markets where ties are the norm rather than the exception. */
const cmpVals = (va, vb, dir) => {
  const na = va == null || va === "", nb = vb == null || vb === "";
  if (na && nb) return 0; if (na) return 1; if (nb) return -1;                   // nulls last either way
  return (typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb))) * dir;
};
const valOf = c => c.s || (r => r[c.k]);
function sortRows(rows, cols, sort) {
  if (!sort) return rows;
  const c = cols.find(x => x.k === sort.k);
  if (!c) return rows;
  const sv = valOf(c), dir = sort.dir || 1;
  const c2 = sort.k2 && sort.k2 !== sort.k ? cols.find(x => x.k === sort.k2) : null;
  const sv2 = c2 ? valOf(c2) : null, dir2 = sort.dir2 || -1;
  return rows.slice().sort((a, b) => {
    const first = cmpVals(sv(a), sv(b), dir);
    if (first !== 0 || !sv2) return first;
    return cmpVals(sv2(a), sv2(b), dir2);
  });
}
const moreBtn = (id, all, shown, step) => all > shown ? `<button class="more" data-more="${id}">show ${Math.min(step, all - shown)} more <span class="mut">(${num(shown)} of ${num(all)})</span></button>` : "";

/* Shared cells */
const stockSym = r => typeof r.stock === "string" ? r.stock : r.stock?.sym || null;
const stockCell = r => { const s = stockSym(r); return s ? `<span class="tk">${esc(s.split(":").pop())}</span>` : NA; };
/* Price sits beside market cap as its own column rather than tucked into the Stock cell, so it can be sorted
   and filtered like every other number. */
const stockClose = r => { const c = typeof r.stock === "object" ? r.stock?.close : ISS.byT.get(r.t)?.stock?.close; return isNum(c) ? c : null; };   // stock is null for issuers with no listed share
const PRICE_COL = { k: "close", h: "Price", f: r => f.px(stockClose(r)), s: stockClose, tip: "Last close of the family's stock, in its own listing currency." };
/* The full return ladder, one definition shared by every family-level table so a column of a given name is the
   same horizon everywhere. */
const RET_COLS = [
  { k: "st_chg", h: "1D", gate: "eq", gateLabel: "Stock", f: r => signed(r.stock?.chg), s: r => r.stock?.chg ?? null },
  { k: "st_w", h: "1W", f: r => signed(r.stock?.w), s: r => r.stock?.w ?? null },
  { k: "st_m1", h: "1M", f: r => signed(r.stock?.m1), s: r => r.stock?.m1 ?? null },
  { k: "st_m3", h: "3M", f: r => signed(r.stock?.m3), s: r => r.stock?.m3 ?? null },
  { k: "st_m6", h: "6M", f: r => signed(r.stock?.m6), s: r => r.stock?.m6 ?? null },
  { k: "st_ytd", h: "YTD", f: r => signed(r.stock?.ytd), s: r => r.stock?.ytd ?? null },
  { k: "st_y1", h: "1Y", f: r => signed(r.stock?.y1), s: r => r.stock?.y1 ?? null },
];
const flags = r => [r.to_junk && '<span class="fl fa">Fallen angel</span>', r.to_ig && '<span class="fl rs">Rising star</span>', r.default && '<span class="fl df">Default</span>'].filter(Boolean).join("");
const lastActCell = r => { const a = r.last_action; return a ? `${f.date(a.date)} ${agTag(a.agency || "snp")} <span class="${a.dir === "down" ? "neg" : "pos"}">${esc(a.from_l)}→${esc(a.to_l)}</span>` : NA; };
/* Issuer name: capped by CSS (.nm), the full name on hover. */
const nameCell = (n, t) => `<span class="nm" title="${esc(t || n)}">${esc(n)}</span>`;

/* ---------------------------------------------------------------- sector + market cap (one column pair shared by every table, 2026-09-23)
   The cockpit's own sector axis (`sector_ck`, GICS-style) where the family's stock is in the cockpit universe, the
   TradingView sector otherwise; market cap from the stock. Rows carry these directly (home boards, issuers, joined
   actions); the bond screener reaches its family row through `via`. */
const SEC_TIP = "Cockpit sector axis (GICS-style) for the family's stock; TradingView sector when the stock is outside the cockpit universe.";
const MCAP_TIP = "Equity market capitalisation of the family's stock, USD.";
const sectorOf = x => x?.sector_ck || x?.sector || null;
const mcapOf = x => x == null ? null : isNum(x.mcap) ? x.mcap : isNum(x.stock?.mcap) ? x.stock.mcap : null;
/* Short cell labels (the select and the hover keep the full names): cockpit axis first, TradingView sectors after. */
const SECTOR_SHORT = { "Information Technology": "Info Tech", "Consumer Discretionary": "Cons Disc", "Consumer Staples": "Cons Staples", "Communication Services": "Comm Svcs",
  "Construction & Infra": "Constr & Infra", "Power & Utilities": "Power & Utils", "Metal & Mining": "Metals & Mining",
  "Technology Services": "Tech Services", "Electronic Technology": "Electronic Tech", "Producer Manufacturing": "Producer Mfg", "Consumer Non-Durables": "Cons Non-Durables",
  "Consumer Durables": "Cons Durables", "Consumer Services": "Cons Services", "Distribution Services": "Distribution Svcs", "Commercial Services": "Commercial Svcs",
  "Industrial Services": "Industrial Svcs", "Health Technology": "Health Tech", "Health Services": "Health Svcs", "Non-Energy Minerals": "Non-Energy Mins",
  "Process Industries": "Process Inds", "Miscellaneous": "Misc", "Government": "Govt" };
function sectorCell(x) {
  const s = sectorOf(x); if (!s) return NA;
  const t = [s, x.sector_ck ? "cockpit sector axis" : "TradingView sector — stock outside the cockpit universe", x.industry, x.market_ck].filter(Boolean).join(" · ");
  return `<span class="sec" title="${esc(t)}">${esc(SECTOR_SHORT[s] || s)}</span>`;
}
const sectorMcapCols = (via = x => x) => [
  { k: "sector", h: "Sector", l: 1, f: r => sectorCell(via(r)), s: r => sectorOf(via(r)), tip: SEC_TIP },
  { k: "mcap", h: "Mkt cap", f: r => f.money(mcapOf(via(r))), s: r => mcapOf(via(r)), tip: MCAP_TIP },
];
const SEC_COLS = sectorMcapCols();
/* Family row behind a bond (columnar row + column index); a bond whose family is missing keeps its own TradingView sector. */
const famRow = (r, C) => ISS.byT.get(r[C.fam ?? C.prefix]) || { sector: C.sector != null ? r[C.sector] : null, industry: C.industry != null ? r[C.industry] : null };

const BOARD_COLS = [
  { k: "t", h: "Ticker", l: 1, gate: "id", gateLabel: "Issuer", f: r => `<span class="tk">${esc(r.t)}</span>` },
  { k: "name", h: "Issuer", l: 1, g: 1, f: r => nameCell(r.name) },
  ...SEC_COLS,
  PRICE_COL,
  { k: "stock", h: "Stock", l: 1, f: stockCell, s: stockSym },
  { k: "official_l", h: "Official", gate: "rate", gateLabel: "Rating", f: r => chip(r.official_l, r.official, agencyTitle(r)) },
  { k: "implied_l", h: "Implied", f: r => chip(r.implied_l, r.implied) },
  { k: "gap", h: "Gap", f: r => gapGlyph(r.gap), tip: "official − market-implied notches: ▼ market harsher, ▲ market kinder" },
  { k: "gs_w", h: "Spread", gate: "spr", gateLabel: "Spread", f: r => f.bp(r.gs_w), tip: "outstanding-weighted g-spread, bp" },
  { k: "gs_10y", h: "10y", f: r => f.bp(r.gs_10y), tip: "g-spread of the ~10y bond, bp" },
  { k: "px_w", h: "Wtd px", f: r => f.px(r.px_w) },
  { k: "px_min", h: "Min px", f: r => f.px(r.px_min) },
  { k: "ytw_w", h: "YTW", f: r => f.yld(r.ytw_w) },
  { k: "out", h: "Debt $B", gate: "size", gateLabel: "Size", f: r => f.bn(r.out) },
  { k: "n", h: "Bonds", f: r => f.int(r.n) },
  { k: "chg_v", h: "1D bond", f: chgVCell },
  { k: "vol", h: "Traded $M", f: tradedCell },
  { k: "st_chg", h: "1D", gate: "eq", gateLabel: "Stock", f: r => signed(r.st_chg) },      // STOCK segment last, as on Universe
  { k: "st_m1", h: "1M", f: r => signed(r.st_m1) },
  { k: "st_y1", h: "1Y", f: r => signed(r.st_y1) },
];
const ACT_BASE = [
  { k: "date", h: "Date", l: 1, gate: "id", gateLabel: "Action", f: r => f.date(r.date) },
  { k: "issuer", h: "Issuer", l: 1, g: 1, f: r => `${nameCell(r.issuer || r.name, r.issuer && r.name && r.issuer !== r.name ? `${r.issuer} — family ${r.name}` : null)} <span class="tk">${esc(r.t)}</span>`, s: r => r.issuer || r.name },
  ...SEC_COLS,
  { k: "to", h: "From → To", f: r => `${chip(r.from_l, r.from)} <span class="dim">→</span> ${chip(r.to_l, r.to)}`, s: r => r.to ?? null },
  { k: "agency", h: "Agency", l: 1, f: r => agTag(r.agency || "snp"), s: r => AGENCY[r.agency || "snp"] || "" },
  { k: "notches", h: "Notches", f: r => signed(r.notches, 0, "") },
  { k: "flags", h: "Flags", l: 1, f: flags, s: r => (r.default ? 3 : r.to_junk ? 2 : r.to_ig ? 1 : 0) },
];
const ACT_STOCK = [                                     // STOCK segment last, as on Universe and the Home boards
  { k: "st_chg", h: "Stock 1D", gate: "eq", gateLabel: "Stock", f: r => signed(r.st_chg) },
  { k: "st_m1", h: "1M", f: r => signed(r.st_m1) },
];
const ACT_TAIL = [
  { k: "official_l", h: "Official now", gate: "rate", gateLabel: "Where it stands now", f: r => chip(r.official_l, r.official, agencyTitle(r)) },
  { k: "implied_l", h: "Implied", f: r => chip(r.implied_l, r.implied) },
  { k: "gs_w", h: "Spread", f: r => f.bp(r.gs_w), tip: "outstanding-weighted g-spread, bp" },
  { k: "out", h: "Debt $B", f: r => f.bn(r.out) },
];
const ACT_COLS = [...ACT_BASE, ...ACT_TAIL, ...ACT_STOCK];
const RAT_COLS = [...ACT_BASE, ...ACT_TAIL, ...ACT_STOCK, { k: "st_y1", h: "1Y", f: r => signed(r.st_y1) }];
const UNI_COLS = [
  { k: "t", h: "Ticker", l: 1, gate: "id", gateLabel: "Issuer", f: r => `<span class="tk">${esc(r.t)}</span>` },
  { k: "name", h: "Issuer", l: 1, g: 1, f: r => `${nameCell(r.name)}${r.kind !== "corporate" ? ' <span class="fl">gov</span>' : ""}` },
  ...SEC_COLS,
  PRICE_COL,
  { k: "stock", h: "Stock", l: 1, f: stockCell, s: stockSym },
  { k: "mkt", h: "Mkt", l: 1, f: mktCell, s: r => r.mkt || "US" },
  { k: "snp", h: "S&P", gate: "rate", gateLabel: "Rating", f: r => chip(r.snp_l, r.snp), s: r => r.snp ?? null, fv: r => r.snp_l },
  { k: "moodys", h: "Moody's", f: r => chip(r.moodys_l, r.moodys), s: r => r.moodys ?? null, fv: r => r.moodys_l },
  { k: "fitch", h: "Fitch", f: r => chip(r.fitch_l, r.fitch), s: r => r.fitch ?? null, fv: r => r.fitch_l },
  { k: "implied", h: "Implied", f: r => chip(r.implied_l, r.implied), s: r => r.implied ?? null, fv: r => r.implied_l },
  { k: "gap", h: "Gap", f: r => gapGlyph(r.gap), tip: "official − market-implied notches: ▼ market harsher, ▲ market kinder" },
  { k: "gs_w", h: "Spread", gate: "spr", gateLabel: "Spread", f: r => f.bp(r.gs_w), tip: "outstanding-weighted g-spread, bp" },
  { k: "gs_10y", h: "10y", f: r => f.bp(r.gs_10y) },
  { k: "dur_w", h: "Dur", f: r => f.n1(r.dur_w), tip: FAM_TIP.dur_w },
  { k: "dts_w", h: "DTS", f: r => f.int(r.dts_w), tip: FAM_TIP.dts_w },
  { k: "dv01_usd", h: "DV01 $/bp", f: r => f.usd(r.dv01_usd), tip: FAM_TIP.dv01_usd },
  { k: "px_w", h: "Wtd px", f: r => f.px(r.px_w) },
  { k: "px_min", h: "Min px", f: r => f.px(r.px_min) },
  { k: "ytw_w", h: "YTW", f: r => f.yld(r.ytw_w) },
  { k: "out", h: "Debt $B", gate: "size", gateLabel: "Size", f: r => f.bn(r.out) },
  { k: "n", h: "Bonds", f: r => f.int(r.n) },
  { k: "chg_v", h: "1D bond", f: chgVCell },
  { k: "out_dist", h: "Distressed $", f: r => r.out_dist > 0 ? f.money(r.out_dist) : NA },
  { k: "last", h: "Last action", l: 1, f: lastActCell, s: r => r.last_action?.date ?? null },
  ...RET_COLS,                                          // STOCK segment last (2026-09-23): ISSUER · RATING · SPREAD · SIZE · STOCK on every family-level table
];

/* ---------------------------------------------------------------- filter plumbing
   Each tab hands its state object + apply() to FCTX; controls carry data-f="key". Text inputs apply
   debounced, checkboxes/selects/chips at once. "listed" is shared across tabs and persisted. */
let FCTX = null;
const applyDebounced = debounce(() => { if (FCTX) FCTX.apply(); }, 220);
function onFilterInput(el, immediate) {
  if (!FCTX) return;
  const k = el.dataset.f, v = el.type === "checkbox" ? el.checked : el.value;
  if (k === "listed") { setListed(v); FCTX.apply(); return; }
  if (k === "sized") { PF.sized = !!v; PF.peers = null; FCTX.apply(); return; }   // a different size band can empty the current cut
  if (k === "face") { PF.face = v; if (TBL.peers) TBL.peers.cf = {}; FCTX.apply(); return; }   // filters are per column set
  FCTX.state[k] = v;
  if (k === "sector") try { localStorage.setItem("bonds-sector-" + ROUTE.tab, v); } catch { /* private window */ }
  immediate ? FCTX.apply() : applyDebounced();
}
/* Sector filter, one per tab, remembered in localStorage["bonds-sector-<tab>"]. Options are the sectors present in
   the rows the tab draws from: the cockpit axis first, then TradingView sectors of families outside the cockpit
   (deduplicated against the cockpit names). A remembered sector absent from the tab's rows falls back to all. */
const readSector = tab => { try { return localStorage.getItem("bonds-sector-" + tab) || ""; } catch { return ""; } };
function sectorGroups(items) {
  const ck = new Set(), tv = new Set();
  for (const x of items) { if (!x) continue; if (x.sector_ck) ck.add(x.sector_ck); else if (x.sector) tv.add(x.sector); }
  const a = [...ck].sort(), b = [...tv].filter(x => !ck.has(x)).sort();
  return { ck: a, tv: b, all: [...a, ...b] };
}
const SEL_TIP = "Show one sector only: the cockpit's sector axis where the family's stock is in the cockpit universe, the TradingView sector otherwise. Remembered per tab.";
function sectorSelect(state, groups, id, src) {
  if (state.sector && !groups.all.includes(state.sector)) state.sector = "";
  const opt = x => `<option${x === state.sector ? " selected" : ""}>${esc(x)}</option>`;
  const opts = groups.tv.length && groups.ck.length ? `<optgroup label="Cockpit sector axis">${groups.ck.map(opt).join("")}</optgroup><optgroup label="TradingView sector (family outside the cockpit)">${groups.tv.map(opt).join("")}</optgroup>` : groups.all.map(opt).join("");
  return `<select data-f="sector"${id ? ` id="${id}"` : ""}${src ? ` data-src="${src}"` : ""} title="${esc(SEL_TIP)}"><option value="">All sectors</option>${opts}</select>`;
}
/* Ratings and Bonds paint their select before their rows load (universe list), then swap in the exact list once. */
function refreshSectorSelect(id, state, groups, src) {
  const sel = $("#" + id); if (!sel || sel.dataset.src === src) return;
  sel.outerHTML = sectorSelect(state, groups, id, src);
}
const chips = (k, opts, cur) => opts.map(([v, l, tip]) => `<button class="chip${v === cur ? " on" : ""}" data-f="${k}" data-v="${v}"${tip ? ` title="${esc(tip)}"` : ""}>${l}</button>`).join("");
const listedBox = () => `<label class="sw"><input type="checkbox" data-f="listed"${LISTED ? " checked" : ""}> Listed only</label>`;

main.addEventListener("click", e => {
  if (e.target.closest("a")) return;                                          // links act on their own
  const fn = e.target.closest(".cfilter");
  if (fn) { e.stopPropagation(); openCM(fn.closest("th"), fn.dataset.cf, fn.dataset.cfk); return; }
  const drop = e.target.closest("[data-cfdrop]");
  if (drop) { const T = TBL[drop.dataset.cfdrop]; if (T?.cf) { delete T.cf[drop.dataset.cfk]; if (T.step) T.shown = T.step; T.rerender(); } return; }
  const clr = e.target.closest("[data-cfclear]");
  if (clr) { const T = TBL[clr.dataset.cfclear]; if (T) { T.cf = {}; if (T.step) T.shown = T.step; T.rerender(); } return; }
  const th = e.target.closest("th[data-k]");
  if (th) {
    if (th.classList.contains("nosort")) return;
    const T = TBL[th.closest(".wrap")?.dataset.tbl]; if (!T) return;
    const k = th.dataset.k, col = T.cols.find(c => c.k === k);
    const keep = T.sort?.k2 && T.sort.k2 !== k ? { k2: T.sort.k2, dir2: T.sort.dir2 } : {};
    T.sort = T.sort && T.sort.k === k ? { k, dir: -T.sort.dir, ...keep } : { k, dir: col?.l ? 1 : -1, ...keep };
    T.rerender(); return;
  }
  const bf = e.target.closest("[data-bface]");
  if (bf) { HF.face[bf.dataset.bface] = bf.dataset.bid; renderBoards(); return; }
  const bo = e.target.closest("[data-bopen]");
  if (bo) { HF.open[bo.dataset.bopen] = !HF.open[bo.dataset.bopen]; renderBoards(); return; }
  const more = e.target.closest("button[data-more]");
  if (more) { const T = TBL[more.dataset.more]; if (T) { T.shown += T.step; T.rerender(); } return; }
  const ch = e.target.closest(".chip[data-f]");
  if (ch) {
    if (!FCTX) return;
    FCTX.state[ch.dataset.f] = ch.dataset.v;
    ch.parentElement.querySelectorAll(`.chip[data-f="${ch.dataset.f}"]`).forEach(c => c.classList.toggle("on", c === ch));
    FCTX.apply(); return;
  }
  const is = e.target.closest("[data-isec]");
  if (is) { setISec(is.dataset.isec); if (ROUTE.t) go(issuerHash(ROUTE.t)); return; }
  const lk = e.target.closest("[data-go]");
  if (lk) { go(lk.dataset.go); return; }
  const tr = e.target.closest("tr[data-t]");
  if (tr && tr.dataset.t) go(issuerHash(tr.dataset.t));
});
main.addEventListener("input", e => { const el = e.target.closest("[data-f]"); if (el && el.type !== "checkbox" && el.tagName !== "SELECT") onFilterInput(el, false); });
main.addEventListener("change", e => { const el = e.target.closest("[data-f]"); if (el && (el.type === "checkbox" || el.tagName === "SELECT")) onFilterInput(el, true); });

/* ================================================================ HOME */
function kpiTile(k) {
  const v = k.value; let val;
  if (!isNum(v)) val = "—";
  else if (k.unit === "%") val = num(v, 2) + "%";
  else if (k.unit === "bp") val = num(v, 0) + " bp";
  else if (k.unit === "$") val = "$" + num(v, 2);
  else if (Number.isInteger(v)) val = num(v, 0) + (k.unit ? `<small>${esc(k.unit.trim())}</small>` : "");
  else val = num(v, 1) + (k.unit ? `<small>${esc(k.unit.trim())}</small>` : "");
  const d = isNum(k.delta) ? signed(k.delta, k.dunit === "bp" ? 1 : 2, k.dunit === "bp" ? " bp" : k.dunit || "") : "";
  return `<div class="kpi"${KPI_TIP[k.label] ? ` title="${esc(KPI_TIP[k.label])}"` : ""}><div class="k">${esc(k.label)}</div><div class="v">${val}</div><div class="d">${d}${k.note ? `<span class="n" title="${esc(k.note)}">${esc(k.note)}</span>` : ""}</div></div>`;
}
function renderHome() {
  const h = D.home;
  if (!h) { main.innerHTML = '<div class="empty pad">home.json is missing — run pipeline/build.py.</div>'; return; }
  const att = (h.attention || []).map(t => `<span class="chip lnk" data-go="${issuerHash(t)}">${esc(t)}</span>`).join("");
  main.innerHTML = `
    <section class="verdict">
      <div class="vrow"><span class="pill ${esc(h.state)}">${esc(h.state)}</span><span class="pill ${esc(h.trend)}">trend · ${esc(h.trend)}</span></div>
      <h1>${esc(h.verdict)}</h1>
      <p class="method">${esc((h.meta?.notes || []).join(" "))}</p>
      ${att ? `<div class="att">Attention:${att}</div>` : ""}
    </section>
    <div class="kpis">${(h.kpis || []).map(kpiTile).join("")}</div>
    <div class="ctl">${listedBox()}${sectorSelect(HF, sectorGroups((h.boards || []).flatMap(b => b.rows)), "homesec")}<span class="dim">click a row for the issuer</span><span class="spacer"></span>${chips("mkt", MKT_CHIPS_H, HF.mkt)}</div>
    ${legendHTML()}
    <div id="boards"></div>`;
  FCTX = { state: HF, apply: renderBoards };
  renderBoards();
}
const HF = { sector: readSector("home"), mkt: "", face: {}, open: {} };
function legendHTML() {
  const items = [["AAA–AA", 730], ["A", 700], ["BBB", 670], ["BBB-", 660], ["BB", 640], ["B", 610], ["CCC", 580], ["D", 530], ["NR", 500]];
  return `<div class="legend"><span class="lt">Colour code</span>${items.map(([l, c]) => chip(l, c)).join("")}<span class="dim">green = investment grade, amber to red = junk, row bars follow the official rating · hover any chip or header for its definition</span></div>`;
}
/* Boards were eleven stacked cards and a very long page. They are now five, grouped by the question each set
   answers, with the members as a face toggle inside one card — so Downgrades and Upgrades are read against each
   other rather than 600 pixels apart. Each face opens with the first ROWS_SHOWN rows and expands on click. */
const BOARD_GROUPS = [
  ["mispriced", "Mispriced against the rating", ["mva", "better", "mva_eu"], "Where the market and the agencies disagree — the first place to look for something the ratings have not caught up with."],
  ["moves", "Rating moves", ["downgrades", "upgrades"], "What the agencies actually did in the last 90 days. Agencies cut fast and raise slowly, so the two faces are not symmetric: upgrades are the rarer and more informative signal."],
  ["edge", "On the edge", ["distressed", "fallen", "rising"], "Names sitting on a line that forces other people to act — the junk boundary in both directions, and the debt the market is already pricing for trouble."],
  ["tape", "Today's tape", ["movers_dn", "movers_up"], "Where bond prices actually moved in the session, volume-weighted. A one-day move is noise more often than not; read it for names that also show up on another board."],
  ["size", "Largest debt stacks", ["biggest"], "The biggest borrowers in the universe — the ones whose spreads set the tone for everyone rated near them."],
];
const ROWS_SHOWN = 12;
/* Market filter: the cockpit market name on each row, rolled up so "Europe" is one click rather than twelve. */
const EU_MKTS = new Set(["UK", "France", "Germany", "Switzerland", "Sweden", "Norway", "Finland", "Denmark", "Netherlands", "Spain", "Italy", "Poland", "Austria", "Belgium", "Ireland", "Portugal"]);
const mktOf = r => r.market_ck || (r.mkt === "EU" ? "Europe" : "United States");
const mktGroup = r => { const m = mktOf(r); return m === "United States" || m === "US" ? "us" : EU_MKTS.has(m) ? "eu" : "row"; };
const MKT_CHIPS_H = [["", "All markets", "Every issuer on the board."], ["us", "United States", "US-domiciled issuers."],
  ["eu", "Europe", "The cockpit's European markets: UK, France, Germany, Switzerland, the Nordics and the rest."],
  ["row", "Rest of world", "Japan, Canada, Hong Kong, Australia, India, Korea and the other markets in the universe."]];
const boardRowsOf = b => {
  const listed = LISTED ? b.rows.filter(isListed) : b.rows;
  const sec = HF.sector ? listed.filter(r => sectorOf(r) === HF.sector) : listed;
  const mkt = HF.mkt ? sec.filter(r => mktGroup(r) === HF.mkt) : sec;
  return { rows: mkt, hidden: b.rows.length - listed.length, hiddenSec: listed.length - sec.length, hiddenMkt: sec.length - mkt.length };
};
function boardTable(b) {
  const { rows, hidden, hiddenSec, hiddenMkt } = boardRowsOf(b);
  const open = HF.open[b.id];
  const shown = open ? rows : rows.slice(0, ROWS_SHOWN);
  const why = `<p class="why">${esc(b.why || "")}</p>`;
  if (!rows.length) {
    return why + `<div class="empty">${hiddenMkt ? "No issuer from this market on this board." : hiddenSec ? `No ${esc(HF.sector)} issuer on this board — pick “All sectors” to see the rest.` : "Every issuer on this board is unlisted — switch “Listed only” off to see them."}</div>`;
  }
  const note = [hidden ? `${hidden} unlisted hidden` : "", hiddenSec ? `${hiddenSec} hidden by sector` : "", hiddenMkt ? `${hiddenMkt} hidden by market` : ""].filter(Boolean).join(" · ");
  return why + tableHTML(b.rows.some(r => r.date != null) ? ACT_COLS : BOARD_COLS, shown, { sortable: false })
    + `<div class="bfoot">${rows.length > ROWS_SHOWN ? `<button class="more" data-bopen="${esc(b.id)}">${open ? "show fewer" : `show all ${rows.length}`}</button>` : ""}<span class="dim">${esc(note)}</span></div>`;
}
function renderBoards() {
  const el = $("#boards"); if (!el) return;
  const byId = new Map((D.home.boards || []).map(b => [b.id, b]));
  el.innerHTML = BOARD_GROUPS.map(([gid, title, ids, why]) => {
    const members = ids.map(i => byId.get(i)).filter(Boolean);
    if (!members.length) return "";
    const cur = members.find(b => b.id === HF.face[gid]) || members[0];
    const faces = members.length > 1
      ? `<div class="ctl faces">${members.map(b => `<button class="chip${b.id === cur.id ? " on" : ""}" data-bface="${esc(gid)}" data-bid="${esc(b.id)}" title="${esc(b.why || "")}">${esc(SHORT_BOARD[b.id] || shortBoard(b.title))} <span class="dim">${boardRowsOf(b).rows.length}</span></button>`).join("")}</div>`
      : "";
    return `<section class="card board"><h3>${esc(title)}${members.length > 1 ? `<span class="cnt">${esc(cur.title)}</span>` : ""}</h3><p class="note">${esc(why)}</p>${faces}${boardTable(cur)}</section>`;
  }).join("");
}
/* Board titles carry their own explanation; inside a face chip only the distinguishing half is wanted. */
const SHORT_BOARD = { mva: "Market harsher", better: "Market kinder", mva_eu: "Europe", downgrades: "Downgrades", upgrades: "Upgrades",
  distressed: "Distressed", fallen: "Fallen-angel watch", rising: "Rising-star watch", movers_dn: "Sold today", movers_up: "Bought today", biggest: "Largest stacks" };
const shortBoard = title => title.split(/\s+[—(]/)[0].trim();

/* ================================================================ ISSUER */
function issuerPicker(msg) {
  const big = (D.home?.boards || []).find(b => b.id === "biggest");
  const att = (D.home?.attention || []).map(t => `<span class="chip lnk" data-go="${issuerHash(t)}">${esc(t)}</span>`).join("");
  return `<section class="card"><h3>${msg || "Pick an issuer"}</h3><p class="note">Type a ticker, company or sub-issuer name in the search box above (press / to focus). Attention list from today's verdict:</p><div class="ctl">${att || '<span class="dim">none</span>'}</div></section>
    ${big ? `<section class="card board"><h3>${esc(big.title)}</h3><p class="why">${esc(big.why || "")}</p>${tableHTML(BOARD_COLS, big.rows, { sortable: false })}</section>` : ""}`;
}
/* ---------------------------------------------------------------- peers (competitor analysis, 2026-09-23)
   The comp table the issuer page was missing: the family-level columns the Universe screener uses, cut to a peer
   group, with the group's median on the last row — so "is this credit cheap or dear against its competitors" is
   one read instead of six searches. Three cuts: the TradingView industry (tightest), the sector axis, or the same
   official rating ±1 notch across every sector ("who else trades like this credit"). A family joins a set only if
   its curve is priced enough to mean something — the board gates: corporate, ≥3 unsecured priced bonds, ≥$1B debt,
   an implied rating — while the issuer itself is always in and always rendered. */
const PEER_MODES = [
  ["industry", "Industry", "Same TradingView industry — the tightest comp set."],
  ["sector", "Sector", "Same sector: the cockpit axis where the stock is in the cockpit universe, the TradingView sector otherwise."],
  ["rating", "Same rating", "Official rating within one notch, every sector — who else trades like this credit."],
];
const PEER_CAP = 40;                                                        // largest N by debt; the rest are counted, not drawn
const peerOK = x => x.kind === "corporate" && isNum(x.gs_w) && isNum(x.implied) && (x.n_gs || 0) >= 3 && (x.out || 0) >= 1e9;
/* An industry bucket alone is not a comp set: TradingView files Morgan Stanley under "Investment Managers" with
   26 boutiques a fiftieth its size, and their median spread says nothing about it. The size gate keeps only
   families within a fifth to five times the issuer's debt — an order of magnitude either way, the same instinct
   as a banker trimming a comp table by revenue. Off when a small issuer would be left with nobody. */
const PEER_BAND = 5;
/* One company, two bond families: a group's US stack and its European stack are separate families (Barclays
   BCS + BARC.L, UBS + UBSG.SW), as are the FINRA root splits (GS + GSGR). They are the same competitor, so a
   comp set counts them once — the larger stack by debt, whose curve is the representative one — or the median is
   pulled twice by whoever happens to be listed twice. 27 of the 1,229 families that pass the gates collide. */
const NAME_SUF = /\b(sponsored|unsponsored|adr|ads|class [abc]|plc|p l c|ag|aktiengesellschaft|s a b|sa|nv|n v|se|ab|asa|oyj|spa|s p a|inc|incorporated|corp|corporation|company|co|group|holding|holdings|ltd|limited|the|and)\b/g;
function nameKey(n) {
  let k = (n || "").toLowerCase().replace(/&/g, " ").replace(/[^a-z0-9 ]/g, " "), prev = null;
  while (prev !== k) { prev = k; k = k.replace(NAME_SUF, " ").replace(/\s+/g, " ").trim(); }
  return k;
}
/* Largest stack per company name; self's twin is always dropped so the issuer is never compared with itself. */
function dedupeByName(list, selfKey) {
  const best = new Map();
  for (const x of list) {
    const k = nameKey(x.name);
    if (k && k === selfKey) continue;
    if (!k) { best.set("#" + x.t, x); continue; }
    const cur = best.get(k);
    if (!cur) best.set(k, x);
    else if ((x.out || 0) > (cur.out || 0)) best.set(k, { ...x, twin: cur.t });
    else best.set(k, { ...cur, twin: x.t });
  }
  return [...best.values()];
}
const peerSized = (r, on) => !on || !isNum(r.out) ? () => true : x => isNum(x.out) && x.out >= r.out / PEER_BAND && x.out <= r.out * PEER_BAND;
const median = a => { const v = a.filter(isNum).sort((x, y) => x - y); return v.length ? (v.length % 2 ? v[(v.length - 1) / 2] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2) : null; };
/* Spread deltas are tinted as credit, not as return: wider than the peer median is the riskier side, so red. */
const dbp = v => isNum(v) ? `<span class="${v > 0 ? "neg" : v < 0 ? "pos" : "zero"}">${v > 0 ? "+" : v < 0 ? "−" : ""}${num(Math.abs(v), 0)}</span>` : NA;
const ord = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
const peerMatch = (r, mode) => mode === "industry" ? x => !!r.industry && x.industry === r.industry
  : mode === "rating" ? x => isNum(r.official) && isNum(x.official) && Math.abs(x.official - r.official) <= 10
  : x => !!sectorOf(r) && sectorOf(x) === sectorOf(r);
const peerLabel = (r, mode) => mode === "industry" ? (r.industry || "this industry") : mode === "rating" ? `${r.official_l || "this rating"} ± 1 notch` : (sectorOf(r) || "this sector");
const peerPool = (r, mode, sized) => { const t = peerMatch(r, mode), z = peerSized(r, sized); return dedupeByName((D.issuers?.rows || []).filter(x => x.t !== r.t && peerOK(x) && t(x) && z(x)), nameKey(r.name)); };
const peerCount = (r, mode, sized) => peerPool(r, mode, sized).length;
/* Peer set + the group's median. Medians EXCLUDE the issuer, so the Δ columns answer "against my competitors"
   rather than "against a group I am a quarter of". */
function peerRows(r, mode, sized, cols) {
  const all = peerPool(r, mode, sized);
  const peers = all.slice().sort((a, b) => (b.out || 0) - (a.out || 0)).slice(0, PEER_CAP);
  /* The two Δ columns are always measured against the credit medians, whichever face is showing. */
  const m = { gs_w: median(peers.map(x => x.gs_w)), gs_10y: median(peers.map(x => x.gs_10y)),
    official: median(peers.map(x => x.official)), dur_w: median(peers.map(x => x.dur_w)) };
  const ext = x => x.ck ? (D.ext?.[x.ck] || null) : null;
  const decorate = x => ({ ...x, ext: ext(x), self: x.t === r.t,
    d_gs: isNum(x.gs_w) && isNum(m.gs_w) ? x.gs_w - m.gs_w : null,
    d_10y: isNum(x.gs_10y) && isNum(m.gs_10y) ? x.gs_10y - m.gs_10y : null });
  const rows = [decorate(r), ...peers.map(decorate)];
  const pr = rows.filter(x => !x.self);
  /* Median row: one entry per numeric column of the face on screen, taken through that column's own accessor. */
  const __med = {};
  for (const c of cols) if (c.num && c.s) __med[c.k] = median(pr.map(c.s));
  const notch = v => isNum(v) ? Math.round(v / 10) * 10 : null;
  const medRow = { t: null, med: true, __med, official: notch(median(pr.map(x => x.official))), implied: notch(median(pr.map(x => x.implied))),
    name: `Peer median${pr.length ? ` · ${pr.length} peer${pr.length === 1 ? "" : "s"}, excluding ${shortName(r.name)}` : ""}`,
    gap: isNum(median(pr.map(x => x.gap))) ? Math.round(median(pr.map(x => x.gap))) : null, d_gs: null, d_10y: null };
  medRow.official_l = spLabel(medRow.official); medRow.implied_l = spLabel(medRow.implied);
  return { rows, med: medRow, m, total: all.length, capped: all.length > PEER_CAP };
}
/* Column order is the point of this table, not a detail: the credit comparison — rating, market's rating, the
   two spreads and the two deltas, with Dur to explain any disagreement between them — comes FIRST, so the whole
   block is on screen before the table starts scrolling sideways. Size and equity context trail behind it. */
/* Peer columns declare ONE value accessor, used for the cell, for sorting AND for the group median, so a column
   can read from wherever its number lives — r.gs_w, r.stock.m1, r.ext.roic — and the median row still comes out
   right without the formatter knowing where the value came from. */
const pcol = (k, h, v, fmt, o = {}) => ({ k, h, s: v, num: true, ...o, f: r => fmt(r.med ? r.__med[k] : v(r), r) });
const idCols = [
  { k: "t", h: "Ticker", l: 1, gate: "id", gateLabel: "Issuer", f: r => r.t ? `<span class="tk">${esc(r.t)}</span>` : "" },
  { k: "name", h: "Issuer", l: 1, g: 1, f: r => `${nameCell(r.name, r.twin ? `${r.name} — the ${r.twin} family is the same company's other bond stack, folded in here so the median counts it once` : null)}${r.self ? ' <span class="fl self">this issuer</span>' : ""}` },
  pcol("mcap", "Mkt cap", r => mcapOf(r), f.money, { tip: MCAP_TIP }),
  pcol("close", "Price", r => stockClose(r), f.px, { tip: PRICE_COL.tip }),
];
const E = (k, mul = 1) => r => { const v = r.ext?.[k]; return isNum(v) ? v * mul : null; };    // a cockpit metric off the joined equity record
const S = k => r => { const v = r.stock?.[k]; return isNum(v) ? v : null; };                   // a stock return already on the issuer row
const pct = v => signed(v);
const rat = (v, dp = 1) => isNum(v) ? num(v, dp) + "×" : NA;
/* Financials and Real Estate carry no ROIC in the cockpit — invested capital is not a meaningful denominator for
   a bank — so the file leaves ROIC and its WACC spread blank and ships ROE instead. Since financials are most of
   this universe, the columns fall back to the equity-side equivalent (ROE, and ROE − cost of equity) and mark the
   cell, rather than showing a blank where the whole analysis lives. */
const roicV = r => { const e = r.ext; return isNum(e?.roic) ? e.roic : isNum(e?.roe) ? e.roe : null; };
const spreadV = r => {
  const e = r.ext;
  if (isNum(e?.roic_spread)) return e.roic_spread;
  return isNum(e?.roe) && isNum(e?.coe) ? e.roe - e.coe * 100 : null;
};
const isEq = r => r.ext && !isNum(r.ext.roic) && isNum(r.ext.roe);
const eqMark = '<span class="sup" title="Equity-side equivalent: return on EQUITY against the cost of equity, because the cockpit leaves ROIC and WACC spreads blank for Financials and Real Estate. Comparable within the financial peer set, not against an industrial\u0027s ROIC.">ᴱ</span>';
const withMark = fmt => (v, r) => isNum(v) ? fmt(v) + (r && !r.med && isEq(r) ? eqMark : "") : NA;
/* Credit: this dashboard's own numbers. Identity and size first (owner's order), then rating, market's rating,
   the two spreads and the two deltas, with Dur to explain any disagreement between them. */
const CREDIT_COLS = [...idCols,
  pcol("st_m1", "1M", S("m1"), pct, { gate: "eq", gateLabel: "Equity" }), pcol("st_y1", "1Y", S("y1"), pct),
  { k: "official_l", h: "Official", gate: "rate", gateLabel: "Rating", s: r => r.official ?? null, fv: r => r.official_l, f: r => chip(r.official_l, r.official, r.med ? "Median official rating of the peer set, rounded to the nearest notch." : agencyTitle(r)) },
  { k: "implied_l", h: "Implied", s: r => r.implied ?? null, fv: r => r.implied_l, f: r => chip(r.implied_l, r.implied) },
  { k: "gap", h: "Gap", s: r => r.gap ?? null, f: r => gapGlyph(r.gap) },
  pcol("gs_w", "Spread", r => r.gs_w ?? null, f.bp, { gate: "spr", gateLabel: "Spread" }),
  { k: "d_gs", h: "Δ med", s: r => r.d_gs ?? null, f: r => dbp(r.d_gs) },
  pcol("gs_10y", "10y", r => r.gs_10y ?? null, f.bp),
  { k: "d_10y", h: "Δ 10y", s: r => r.d_10y ?? null, f: r => dbp(r.d_10y) },
  pcol("dur_w", "Dur", r => r.dur_w ?? null, f.n1, { tip: FAM_TIP.dur_w }),
  pcol("dts_w", "DTS", r => r.dts_w ?? null, f.int, { tip: FAM_TIP.dts_w }),
  pcol("ytw_w", "YTW", r => r.ytw_w ?? null, f.yld),
  pcol("out", "Debt $B", r => r.out ?? null, f.bn, { gate: "size", gateLabel: "Size" }),
  pcol("px_w", "Wtd px", r => r.px_w ?? null, f.px),
  pcol("n", "Bonds", r => r.n ?? null, f.int),
];
/* Performance: the equity read on the same peer set. Returns come off the issuer's own stock record (present
   for every listed family); the derived momentum and liquidity metrics come from the cockpit join. Official and
   Spread ride along at the end so a momentum leader that the credit market dislikes is visible in one row. */
const PERF_COLS = [...idCols,
  pcol("st_w", "1W", S("w"), pct, { gate: "eq", gateLabel: "Returns" }), pcol("st_m1", "1M", S("m1"), pct), pcol("st_m3", "3M", S("m3"), pct),
  pcol("st_m6", "6M", S("m6"), pct), pcol("st_ytd", "YTD", S("ytd"), pct), pcol("st_y1", "1Y", S("y1"), pct),
  pcol("mom", "Mom", E("mom_score"), v => f.n1(v), { gate: "qual", gateLabel: "Momentum", tip: "Cockpit momentum score: the name's percentile within its region on a 30/40/30 blend of 1M, 3M and 6M return. 100 = strongest in its market." }),
  pcol("accel", "Accel", E("accel"), v => signed(v), { tip: "Momentum acceleration from the cockpit: recent return running ahead of (+) or behind (−) the longer trend." }),
  pcol("hi52", "Off high", E("from_52w_high"), pct, { tip: "Distance below the 52-week high, %." }),
  pcol("atr", "ATR %", E("atr_pct"), v => f.n1(v), { tip: "Average true range as a % of price — the name's daily noise level. Compare returns against it: a 10% move on a 4% ATR name is a real move; on a 12% ATR name it is a Tuesday." }),
  pcol("liq", "$/day", E("avg_val20"), f.money, { tip: "20-day average traded value in the stock, USD per day — the liquidity floor on any position." }),
  { k: "official_l", h: "Official", gate: "rate", gateLabel: "Credit", s: r => r.official ?? null, fv: r => r.official_l, f: r => chip(r.official_l, r.official, r.med ? "Median official rating of the peer set." : agencyTitle(r)) },
  pcol("gs_w", "Spread", r => r.gs_w ?? null, f.bp),
];
/* Fundamentals: the cockpit's equity metrics, joined by the family's cockpit symbol. The cockpit deliberately
   nulls EV multiples, gross/FCF margin and net debt/EBITDA for Financials and Real Estate (ROE substitutes for
   ROIC there) — and financials dominate the bond universe, so those blanks are by design. P/B and ROE are the
   columns that work across the whole set. */
const FUND_COLS = [...idCols,
  pcol("fwd_pe", "Fwd P/E", E("fwd_pe"), v => f.n1(v), { gate: "val", gateLabel: "Valuation", tip: "Forward price/earnings on next-fiscal-year consensus." }),
  pcol("pb", "P/B", E("pb"), v => f.n1(v), { tip: "Price to book value. The one multiple that works across the financials that dominate this universe." }),
  pcol("ev_ebitda", "EV/EBITDA", E("ev_ebitda_now"), v => rat(v), { tip: "Enterprise value to EBITDA — the whole-company multiple a bondholder cares about, because EV includes the debt. Nulled for Financials and Real Estate by the cockpit's method." }),
  pcol("fcf_yield", "FCF yld", E("fcf_yield"), pct, { tip: "Free cash flow as a % of market cap — the cash actually available to service debt and return to holders." }),
  pcol("op_margin", "Op mgn", E("op_margin"), pct, { gate: "qual", gateLabel: "Quality & returns", tip: "Operating margin, %." }),
  pcol("rev_g", "Rev g", E("rev_g"), pct, { tip: "Revenue growth, %." }),
  pcol("roic", "ROIC", roicV, withMark(pct), { tip: "Return on invested capital, % — what the business earns on every dollar of capital put into it. Cells marked ᴱ are return on EQUITY: the cockpit leaves ROIC blank for Financials and Real Estate, where invested capital is not a meaningful denominator." }),
  pcol("roic_spread", "ROIC−WACC", spreadV, withMark(pct), { tip: "ROIC minus the company's own cost of capital, in percentage points — the single best test of whether growth creates or destroys value. Positive = the business earns more than its capital costs and is worth growing; negative = every dollar reinvested is worth less than a dollar. Because each name is charged its own cost of capital, it compares cleanly across countries. Cells marked ᴱ are ROE minus cost of EQUITY, the financial-sector equivalent." }),
  pcol("wacc", "WACC", E("wacc", 100), pct, { tip: "Weighted average cost of capital, % — the blended return debt and equity holders together demand. Read it next to the bond Spread: WACC is what the WHOLE capital structure costs, the spread is what the debt half costs. A company whose bonds are cheap but whose WACC is high is carrying its cost in the equity." }),
  pcol("nd_ebitda", "ND/EBITDA", E("nd_ebitda"), v => rat(v), { gate: "size", gateLabel: "Leverage", tip: "Net debt to EBITDA — the leverage number that reconciles to the credit rating. Roughly: under 2× is conservative, 3–4× is where BBB lives, over 5× is high yield territory. Nulled for Financials and Real Estate." }),
  pcol("de", "D/E", E("de"), v => f.n1(v), { tip: "Debt to equity — the leverage fallback where net debt/EBITDA is not meaningful." }),
  pcol("div_yield", "Div yld", E("div_yield"), pct, { tip: "Dividend yield, %." }),
  { k: "official_l", h: "Official", gate: "rate", gateLabel: "Credit", s: r => r.official ?? null, fv: r => r.official_l, f: r => chip(r.official_l, r.official, r.med ? "Median official rating of the peer set." : agencyTitle(r)) },
  pcol("gs_w", "Spread", r => r.gs_w ?? null, f.bp),
];
const PEER_FACES = [
  ["credit", "Credit", "This dashboard's own numbers: ratings, spreads and the two peer deltas.", CREDIT_COLS],
  ["perf", "Performance", "The equity read on the same peer set: returns, momentum, volatility and liquidity.", PERF_COLS],
  ["fund", "Fundamentals", "The cockpit's fundamentals for the same peer set: multiples, margins, growth, ROIC−WACC and leverage.", FUND_COLS],
];
const faceCols = k => (PEER_FACES.find(x => x[0] === k) || PEER_FACES[0])[3];
/* Ranked, plain-English read of where the issuer sits: level, then the duration-neutral 10y comparison (the two
   spread columns disagree whenever a company's debt is longer than the group's), then rating vs market. */
function peerVerdict(r, P, mode) {
  const peers = P.rows.filter(x => !x.self), n = peers.length, m = P.m, label = peerLabel(r, mode);
  if (!n) return `No other family in ${esc(label)} has enough priced bonds to rank against.`;
  const out = [];
  if (isNum(r.gs_w) && isNum(m.gs_w)) {
    const rank = peers.filter(x => isNum(x.gs_w) && x.gs_w > r.gs_w).length + 1, d = r.gs_w - m.gs_w;
    const where = rank === 1 ? `the widest of ${n + 1}` : rank === n + 1 ? `the tightest of ${n + 1}` : `the ${ord(rank)} widest of ${n + 1}`;
    out.push(`<b>${esc(shortName(r.name))}</b> is ${where} in ${esc(label)} on weighted spread — <b>${f.bp(r.gs_w)} bp</b> against a peer median of ${f.bp(m.gs_w)} bp (${Math.abs(d) < 1 ? "in line" : `${num(Math.abs(d), 0)} bp ${d > 0 ? "wider" : "tighter"}`}).`);
  }
  if (isNum(r.gs_10y) && isNum(m.gs_10y)) {
    const d = r.gs_10y - m.gs_10y, dw = isNum(r.dur_w) && isNum(m.dur_w) ? r.dur_w - m.dur_w : null;
    out.push(`At the 10-year point — same maturity, so no duration in the comparison — ${f.bp(r.gs_10y)} bp against ${f.bp(m.gs_10y)} bp (${Math.abs(d) < 1 ? "in line" : `${num(Math.abs(d), 0)} bp ${d > 0 ? "wider" : "tighter"}`})${isNum(dw) && Math.abs(dw) >= 1 ? `; its bonds average ${f.n1(r.dur_w)} years of duration against ${f.n1(m.dur_w)} for the group, which is where a gap between the two spread columns comes from` : ""}.`);
  }
  if (isNum(r.official)) {
    const harsher = peers.filter(x => isNum(x.gap) && x.gap > 0).length, g = r.gap, a = Math.abs(g || 0);
    out.push(`Rated <b>${esc(r.official_l)}</b>${isNum(m.official) ? `, peer median ${esc(spLabel(Math.round(m.official / 10) * 10))}` : ""}; the market prices it ${!isNum(g) ? "without an implied rating" : g === 0 ? "in line with that rating" : `<b>${wordsN(a)} notch${a > 1 ? "es" : ""} ${g > 0 ? "harsher" : "kinder"}</b>`}, and ${harsher} of ${n} peers trade harsher than their own rating.`);
  }
  if (out.length && isNum(r.px_rates_w) && isNum(r.px_credit_w)) {
    /* close = 100 + px_rates + px_credit per bond, so the weighted parts add back to the weighted price of the
       bonds that carry a yield (a hair off Wtd px, which also counts floaters and perpetuals). */
    const ra = r.px_rates_w, cr = r.px_credit_w, px = 100 + ra + cr, big = Math.abs(ra) >= Math.abs(cr) ? "rates" : "credit";
    const term = (v, w) => `${v < 0 ? "−" : "+"} ${num(Math.abs(v), 1)} ${w}`;
    const read = Math.abs(ra) < 1 && Math.abs(cr) < 1 ? "the debt trades at par, neither rates nor credit is moving the price"
      : big === "rates" ? (ra < 0 ? "the discount is mostly duration — coupons below today's government yields — not distress" : "the premium is mostly coupons above today's government yields, not the credit")
      : (cr < 0 ? "the discount is mostly credit — the market's charge for this borrower — not rates" : "the bonds trade above their government-curve value, a tender or a stale quote rather than credit");
    out.push(`Weighted price <b>${num(px, 1)}</b> = par ${term(ra, "rates")} ${term(cr, "credit")}: ${read}.`);
  }
  if (!out.length) return `<b>${esc(shortName(r.name))}</b> has no priced curve of its own — not enough unsecured bonds with a usable print to place it. The ${n} comparable ${esc(label)} ${n === 1 ? "family" : "families"} below are the context it would be read against.`;
  return out.join(" ");
}
const PF = { t: null, peers: null, sized: true, face: "credit" };
function peersCard() {
  return `<section class="card" id="peers"><h3>Peers <span class="cnt" id="pcnt"></span></h3>
    <p class="note" id="pnote"></p>
    <div class="ctl" id="pctl"></div><p class="why" id="pverdict"></p><div id="ptable"></div></section>`;
}
const FACE_NOTE = {
  credit: "This dashboard's own numbers for a comp group, with the group's median on the last row. <b>Δ med</b> and <b>Δ 10y</b> are each issuer's spread minus that median — wider is tinted red, because a spread gap reads as credit risk, not as return. Δ med is duration-contaminated and Δ 10y is not, so when they disagree the <b>Dur</b> column is the reason.",
  perf: "The equity read on the same peer set: returns straight off each family's stock, then the cockpit's momentum, volatility and liquidity metrics. <b>Official</b> and <b>Spread</b> ride along at the end, so a momentum leader the credit market dislikes shows up in one row.",
  fund: "The cockpit's fundamentals for the same peer set, joined by each family's stock symbol. The cockpit deliberately leaves EV/EBITDA, ND/EBITDA and the cash-flow margins blank for <b>Financials and Real Estate</b> (ROE substitutes for ROIC there) — those gaps are by design, and P/B, ROE and D/E are the columns that work across the whole set.",
};
function renderPeers() {
  const r = ISS.byT.get(ROUTE.t), box = $("#ptable"); if (!r || !box) return;
  if (PF.t !== r.t) { PF.t = r.t; PF.sized = true; PF.peers = null; }
  const cnt = sized => Object.fromEntries(PEER_MODES.map(([k]) => [k, peerCount(r, k, sized)]));
  let counts = cnt(PF.sized);
  if (PF.sized && !PEER_MODES.some(([k]) => counts[k] >= 3)) { PF.sized = false; counts = cnt(false); }   // nobody that size: fall back to the raw bucket
  if (!PF.peers) PF.peers = counts.industry >= 3 ? "industry" : counts.sector >= 3 ? "sector" : "rating";
  if (!counts[PF.peers] && PEER_MODES.some(([k]) => counts[k])) PF.peers = PEER_MODES.find(([k]) => counts[k])[0];
  FCTX = { state: PF, apply: renderPeers };
  const cols = faceCols(PF.face);
  const T = TBL.peers = { cols, sort: TBL.peers?.sort || { k: "gs_w", dir: -1 }, cf: TBL.peers?.cf || {}, rerender: renderPeers };
  if (!cols.some(c => c.k === T.sort.k)) T.sort = { k: "mcap", dir: -1 };                   // the face changed under the sort
  const P = peerRows(r, PF.peers, PF.sized, cols);
  T.rowsAll = () => P.rows;
  $("#pnote").innerHTML = FACE_NOTE[PF.face] + " A family joins a set only with ≥3 unsecured priced bonds and ≥$1B of debt, so the medians mean something. Click a row to open it, or a header's ▾ to filter the column.";
  $("#pctl").innerHTML = chips("face", PEER_FACES.map(([k, l, tip]) => [k, l, tip]), PF.face)
    + `<span class="sep"></span>` + chips("peers", PEER_MODES.map(([k, l, tip]) => [k, `${l} <span class="dim">${counts[k]}</span>`, tip]), PF.peers)
    + `<span class="sep"></span><label class="sw" title="Keep only families with between a fifth and five times ${esc(shortName(r.name))}'s ${f.bn(r.out)}B of debt. An industry bucket on its own mixes a company with rivals a fiftieth its size, and their median spread says nothing about it."><input type="checkbox" data-f="sized"${PF.sized ? " checked" : ""}> Similar size only</label>`;
  $("#pverdict").innerHTML = peerVerdict(r, P, PF.peers);
  $("#pcnt").textContent = `${peerLabel(r, PF.peers)} · ${P.total} peer${P.total === 1 ? "" : "s"}${PF.sized ? ` within ⅕–5× its debt` : ""}${P.capped ? `, largest ${PEER_CAP} by debt shown` : ""}`;
  for (const k in T.cf) if (!cols.some(c => c.k === k)) delete T.cf[k];        // a face change can strand a filter
  const shown = applyCF(T, P.rows, x => x.self);
  const sorted = sortRows(shown, cols, T.sort);
  box.innerHTML = cfBar("peers") + tableHTML(cols, [...sorted, P.med], { id: "peers", sort: T.sort, rowCls: x => x.self ? "self" : x.med ? "med" : "" });
}
function renderIssuer() {
  const t = ROUTE.t;
  if (!t) { main.innerHTML = issuerPicker(); return; }
  const r = ISS.byT.get(t);
  if (!r) { main.innerHTML = issuerPicker(`No issuer family “${esc(t)}”`); return; }
  lastIssuer = t; renderNav();
  const sec = ROUTE.sec || "overview"; if (sec !== ISEC) setISec(sec);     // the hash decides; remember what is shown
  const s = r.stock;
  const tvStock = s?.sym ? `https://www.tradingview.com/symbols/${esc(s.sym.replace(":", "-"))}/` : null;
  const tvBond = r.bench ? `https://www.tradingview.com/symbols/${esc(r.bench.replace(":", "-"))}/` : null;
  const subs = (r.subs || []).map(x => `<span class="chip">${esc(x.name)} <b>${f.money(x.out)}</b></span>`).join("");
  const sibs = (r.siblings || []).map(x => `<span class="chip lnk" data-go="${issuerHash(x)}" title="another bond family sharing this stock">↔ ${esc(x)}</span>`).join("");
  main.innerHTML = `
    <section class="card ihead">
      <div>
        <h1>${esc(r.name)} <span class="tk big">${esc(r.t)}</span>${mktChip(r)}${r.kind && r.kind !== "corporate" ? `<span class="pill">${esc(r.kind)}</span>` : ""}</h1>
        <div class="meta">${[r.sector, r.industry, r.country].filter(Boolean).map(esc).join(" · ")} · ${f.int(r.n)} bonds · ${f.money(r.out)} face${isNum(r.dv01_usd) ? ` · <span title="${esc(FAM_TIP.dv01_usd)}">DV01 ${f.usd(r.dv01_usd)}/bp</span>` : ""}${r.n_subs > 1 ? ` across ${r.n_subs} sub-issuers` : ""} · maturities ${f.date(r.mat_min)} → ${f.date(r.mat_max)}${r.t.includes("/") ? ` · <span title="a family split off from the FINRA root because the symbol root is shared by unrelated companies">split family under FINRA root ${esc(r.t.split("/")[0])}</span>` : ""}</div>
        <div class="subs">${subs}${sibs}</div>
      </div>
      <div class="links">${tvStock ? `<a href="${tvStock}" target="_blank" rel="noopener">Stock on TradingView ↗</a>` : '<span class="mut">no listed stock matched</span>'}${tvBond ? `<a href="${tvBond}" target="_blank" rel="noopener">Benchmark bond ↗</a><span class="mut">${esc(r.bench_desc || r.bench)}</span>` : ""}</div>
    </section>
    <section class="card strip">${stockStrip(r)}</section>
    ${isecBar(r, sec)}
    ${sec === "peers" ? peersCard() : sec === "bonds" ? bondsCard() : overviewHTML(r)}`;
  if (sec === "peers") { renderPeers(); ensureExt().then(() => { if (ROUTE.t === r.t) renderPeers(); }); }   // cockpit equity metrics, once per session
  else if (sec === "bonds") drawIssuerBonds(r);
  else { drawRatingHistory(r); drawHistChart(r); drawIssuerBonds(r); }     // drawIssuerBonds also draws the issuer curve
}
/* The three sections. Only the chosen one is in the DOM: the others are not rendered, not hidden. */
const ISEC_TIP = {
  overview: "Ratings trails, recent actions, bond-vs-stock chart and the issuer curve — the read on this family.",
  peers: "Comp table against industry / sector / same-rating peers, with credit, performance and fundamentals faces.",
  bonds: "Every bond of the family with terms, price, risk and ratings — sortable, filterable by column.",
};
const isecBar = (r, sec) => `<div class="ctl isec" role="tablist" aria-label="Issuer page section">${[["overview", "Overview"], ["peers", "Peers"], ["bonds", `Bonds <span class="dim">${f.int(r.n)}</span>`]]
  .map(([k, l]) => `<button class="chip${k === sec ? " on" : ""}" role="tab" aria-selected="${k === sec}" data-isec="${k}" title="${esc(ISEC_TIP[k])}">${l}</button>`).join("")}</div>`;
const bondsCard = () => `<section class="card"><h3>Bonds <span class="cnt" id="bcnt"></span></h3><div id="ibonds"><div class="loading">loading bonds.json (10 MB, parsed once)…</div></div></section>`;
function overviewHTML(r) {
  return `<div class="grid g2">
      <section class="card rp">${ratingsPanel(r)}<p class="note chartcap">Issuer-level rating history, one line per agency — dots mark actions (green up, red down); a flat line is a rating held unchanged since that date.</p><div id="stepbox"><div class="loading">drawing…</div></div><div class="actlist" id="actlist"></div></section>
      <section class="card"><h3>Bond vs stock</h3><p class="note" id="histcap">${r.bench_desc ? `Benchmark bond ${esc(r.bench_desc)} — price on the left axis, stock close on the right, the 10y Treasury yield as a faint dashed line.` : "No benchmark bond selected for this family."}</p><div id="histbox"><div class="loading">loading history…</div></div></section>
    </div>
    <section class="card"><h3>Issuer curve <span class="cnt">yield-to-worst vs years to maturity</span></h3><p class="note" id="curvenote">Each dot is one corporate bond (hollow = secured / pass-through paper, red = distressed). Grey line: today's government curve of the family's main currency. Dashed: what ${esc(r.official_l || "same-rated")}-rated peers trade at — the calibration median spread per maturity bucket, added to the curve.</p><div id="curvebox"><div class="loading">loading bonds.json (10 MB, parsed once)…</div></div></section>`;
}
function stockStrip(r) {
  const s = r.stock;
  if (!s) return '<div class="mut">unlisted / not matched — no equity to read these bonds against.</div>';
  const m = (k, v, cls = "") => `<div class="m ${cls}" title="${esc(cls === "close" ? "Last stock close." : STRIP_TIP[k] || "")}"><span class="k">${k}</span><span class="v">${v}</span></div>`;
  let range = "";
  if (isNum(s.hi52) && isNum(s.lo52) && s.hi52 > s.lo52 && isNum(s.close)) {
    const p = Math.max(0, Math.min(1, (s.close - s.lo52) / (s.hi52 - s.lo52)));
    range = `<div class="range"><span>52w ${num(s.lo52, 2)}</span><div class="bar"><i style="left:${(p * 100).toFixed(1)}%"></i></div><span>${num(s.hi52, 2)}</span><span class="dim">${signed((s.close / s.hi52 - 1) * 100, 1)} off high</span></div>`;
  }
  return m(esc(s.sym), f.px(s.close), "close") + m("1D", signed(s.chg)) + m("1W", signed(s.w)) + m("1M", signed(s.m1)) + m("3M", signed(s.m3))
    + m("6M", signed(s.m6)) + m("YTD", signed(s.ytd)) + m("1Y", signed(s.y1)) + m("Mkt cap", f.money(s.mcap)) + range;
}
function ratingsPanel(r) {
  const ag = `<div class="agencies">
    <div title="${esc(AG_TIP.snp)}">S&amp;P ${chip(r.snp_l, r.snp, null, true)}</div><div title="${esc(AG_TIP.moodys)}">Moody's ${chip(r.moodys_l, r.moodys, null, true)}</div><div title="${esc(AG_TIP.fitch)}">Fitch ${chip(r.fitch_l, r.fitch, null, true)}</div>
    <div title="${esc(AG_TIP.official)}">Official · ${AGENCY[r.agency] || "harshest"} ${chip(r.official_l, r.official, null, true)}</div><div title="${esc(AG_TIP.implied)}">Market-implied ${chip(r.implied_l, r.implied, null, true)}</div></div>`;
  const jd = r.junk_dist; let junk;
  if (!isNum(jd) || r.official == null || r.official === 500) junk = "No agency rating on the family's bonds.";
  else if (jd > 0) junk = `<b>${esc(r.official_l)}</b>: ${wordsN(jd)} notch${jd > 1 ? "es" : ""} above junk.`;
  else if (jd === 0) junk = `<b>${esc(r.official_l)}</b>: top of junk, one notch below investment grade.`;
  else junk = `<b>${esc(r.official_l)}</b>: ${wordsN(1 - jd)} notches below investment grade.`;
  const split = r.split ? `<p><span class="fl split">Split-rated</span> ${["snp", "moodys", "fitch"].filter(a => r[a + "_l"]).map(a => `${AGENCY[a]} ${esc(r[a + "_l"])}`).join(" · ")} — the harshest agency sets the official rating.</p>` : "";
  let mkt;
  if (!isNum(r.implied)) mkt = "Not enough unsecured priced bonds to imply a rating from spreads.";
  else {
    const g = r.gap, n = Math.abs(g || 0), rel = g > 0 ? `${wordsN(n)} notch${n > 1 ? "es" : ""} below` : g < 0 ? `${wordsN(n)} notch${n > 1 ? "es" : ""} above` : "in line with";
    mkt = `Market prices ${esc(shortName(r.name))} like <b>${esc(r.implied_l)}</b>, ${rel} ${AGENCY[r.agency] || "the official"}'s ${esc(r.official_l || "rating")}, on a weighted g-spread of <b>${f.bp(r.gs_w)} bp</b>${isNum(r.n_gs) ? ` across ${r.n_gs} unsecured priced bond${r.n_gs === 1 ? "" : "s"}` : ""}.`
      + (r.n_old * 4 >= r.n_gs && r.n_old ? ` <span class="fl old" title="More than 5 days old. Each spread uses the government curve of its own price date, but this read may lag the market.">${r.n_old} of ${r.n_gs} price${r.n_gs === 1 ? "" : "s"} old</span>` : "");
  }
  return `<h3>Ratings <a class="glink" href="#tab=about&sec=guide" title="Agency ladders, default rates, how to read a notch">how to read ratings ↗</a> <a class="glink" href="#tab=about&sec=issuerguide" title="What every panel on this page is for, and the questions it is laid out to answer">how to read this page ↗</a></h3>${ag}<p>${junk}</p>${split}<p>${mkt}</p>${lastLines(r)}`;
}
/* Last action, one short line per agency (newest first): the agency's latest move from last_by; an agency whose
   trail has a level but no move yet reads "Baa2 since 2021-03-22" (Moody's trails start as the current rating with
   its effective date). Rows built before last_by existed fall back to the single last_action line. */
const actLine = (ag, a) => `${agTag(ag)} <b>${f.date(a.date)}</b> ${chip(a.from_l, a.from)} → ${chip(a.to_l, a.to)} (${signed(a.notches, 0, "")})${a.issuer && a.issuer !== ISS.byT.get(a.fam ?? a.prefix)?.name ? ` on ${esc(a.issuer)}` : ""}${flags(a) ? " " + flags(a) : ""}`;
function lastLines(r) {
  const lines = [];
  if (r.last_by) {
    for (const ag of AG_ORDER) {
      const a = r.last_by[ag], h = r[ag + "_hist"];
      if (a) lines.push({ d: a.date, html: actLine(ag, a) });
      else if (h?.length) { const p = h[h.length - 1]; lines.push({ d: p.date, html: `${agTag(ag)} ${chip(agLabel(ag, p.code), p.code)} since <b>${f.date(p.date)}</b>`, title: `${AGENCY[ag]}'s current rating with its effective date — no change on the trail yet; changes accumulate from here on.` }); }
    }
  } else if (r.last_action) lines.push({ d: r.last_action.date, html: actLine(r.last_action.agency || "snp", r.last_action) });
  lines.sort((x, y) => x.d < y.d ? 1 : x.d > y.d ? -1 : 0);
  const tally = `${f.int(r.n_actions)} action${r.n_actions === 1 ? "" : "s"} on record; last 90 days ${r.down_90 || 0} down / ${r.up_90 || 0} up.`;
  if (!lines.length) return `<p class="mut">No rating actions on record for this family.</p>`;
  return `<div class="lastby"><div class="k">Last action by agency</div>${lines.map(l => `<p class="mut"${l.title ? ` title="${esc(l.title)}"` : ""}>${l.html}</p>`).join("")}</div><p class="mut">${tally}</p>`;
}
/* Rating history as a step chart, one line per agency: the issuer-level *_hist trails when the pipeline ships
   them; an agency without a trail is reconstructed from its actions (a synthetic start six months before the
   first action shows the level it moved from). A one-point trail (Moody's today) is a flat line from its date. */
function drawRatingHistory(r) {
  const hasTrail = ag => !!r[ag + "_hist"]?.length;
  const draw = (acts = []) => {
    const box = $("#stepbox"); if (!box || ROUTE.t !== r.t) return;
    const series = AG_ORDER.map(ag => {
      let pts = r[ag + "_hist"] || [];
      if (!pts.length) { const a = acts.filter(x => x.agency === ag); if (a.length) pts = [{ date: shiftDate(a[0].date, -180), code: a[0].from }, ...a.map(x => ({ date: x.date, code: x.to }))]; }
      return { name: AGENCY[ag], pts, color: AG_COLOR[ag], dash: AG_DASH[ag], labelOf: c => agLabel(ag, c) };
    }).filter(x => x.pts.length);
    stepChart(box, { series, end: asOf(), labelOf: spLabel, height: 190, empty: "no rating history on record" });
  };
  if (AG_ORDER.some(hasTrail)) draw();
  ensureActions().then(() => {
    if (ROUTE.t !== r.t) return;
    const acts = ACT.byFam.get(r.t) || [];
    if (AG_ORDER.some(ag => !hasTrail(ag) && acts.some(a => a.agency === ag)) || !AG_ORDER.some(hasTrail)) draw(acts);
    const el = $("#actlist"); if (!el) return;
    const recent = acts.slice(-6).reverse();
    el.innerHTML = recent.length ? `Recent actions: ` + recent.map(a => `<span>${f.date(a.date)}</span> ${agTag(a.agency)} ${esc(a.issuer)} ${esc(a.from_l)}→${esc(a.to_l)}${flags(a)}`).join(" · ") : "";
  });
}
async function drawHistChart(r) {
  const seed = '<div class="empty">history seeding — run pipeline/history.py</div>';
  if (D.histIndex?.tickers && !D.histIndex.tickers.includes(r.t)) { const b = $("#histbox"); if (b) b.innerHTML = seed; return; }
  const [h, us] = await Promise.all([getHist(r.t), getUs10y()]);
  const box = $("#histbox"); if (!box || ROUTE.t !== r.t) return;
  if (!h || !(h.bond?.price?.length || h.stock?.close?.length)) { box.innerHTML = seed; return; }
  const series = [];
  // bond blue vs stock orange: the most distinguishable pair, in both themes and for colour-blind readers
  if (h.bond?.price?.length) series.push({ name: "bond price", pts: h.bond.price, axis: "l", color: PAL.blue, width: 1.8, fmt: v => num(v, 2) });
  if (h.stock?.close?.length) series.push({ name: `${h.stock.sym} close`, pts: h.stock.close, axis: "r", color: PAL.orange, width: 1.6, fmt: v => num(v, 2) });
  if (us?.y?.length) series.push({ name: "US 10y yield", pts: us.y, axis: "free", color: PAL.muted, dash: "3 3", width: 1.2, fmt: v => num(v, 2) + "%" });
  lineChart(box, { series, height: 280 });
  const cap = $("#histcap");
  if (cap && h.bond?.desc) cap.textContent = `Benchmark bond ${h.bond.desc} (${h.bond.sym}) — price, left axis · stock close, right axis · 10y Treasury yield faint · history since ${h.bond.price?.[0]?.[0] || "—"}.`;
}
const TENORS = [["US01MY", "1M", 1 / 12], ["US03MY", "3M", 0.25], ["US06MY", "6M", 0.5], ["US01Y", "1Y", 1], ["US02Y", "2Y", 2], ["US03Y", "3Y", 3],
  ["US05Y", "5Y", 5], ["US07Y", "7Y", 7], ["US10Y", "10Y", 10], ["US20Y", "20Y", 20], ["US30Y", "30Y", 30]];
const BUCKET_MID = { "1-3y": 2, "3-7y": 5, "7-15y": 11, "15-30y": 22.5 };
const treasuryPts = () => { const t = D.curve?.treasury || D.home?.curve || {}; return TENORS.map(([k, , y]) => isNum(t[k]?.y) ? [y, t[k].y] : null).filter(Boolean); };
/* Government curve of another currency from curve.json `curves` (TVC names: DE02Y, GB10Y …), on the Treasury tenor grid. */
const curvePts = cc => { if (!cc || cc === "US") return treasuryPts(); const cv = D.curve?.curves || {}; return TENORS.map(([k, , y]) => isNum(cv[cc + k.slice(2)]) ? [y, cv[cc + k.slice(2)]] : null).filter(Boolean); };
function curveAt(p, yrs) {
  if (!p?.length) return null;
  if (yrs <= p[0][0]) return p[0][1];
  for (let i = 1; i < p.length; i++) if (yrs <= p[i][0]) { const [x0, y0] = p[i - 1], [x1, y1] = p[i]; return y0 + (y1 - y0) * (yrs - x0) / (x1 - x0); }
  return p[p.length - 1][1];
}
/* Rating-peer line: calibration median spread of the issuer's official code per bucket, at bucket midpoints, on top of
   the government curve handed in (Treasuries + US calibration, or Bunds/gilts + the European calibration). */
function peerLine(code, cal = D.curve?.calibration, gov = treasuryPts()) {
  if (!cal || !isNum(code)) return [];
  return (D.curve?.buckets || Object.keys(BUCKET_MID)).map(b => {
    const c = cal[b]?.[String(code)], mid = BUCKET_MID[b], ty = mid != null ? curveAt(gov, mid) : null;
    return c && isNum(c.median) && isNum(ty) ? [mid, ty + c.median / 100] : null;
  }).filter(Boolean);
}
/* Main currency of a family: the currency carrying the most face (USD equivalent) across its bonds — USD for every FINRA-only family. */
function mainCcy(rows, C) {
  if (C.ccy == null) return "USD";
  const by = new Map();
  for (const r of rows) { const c = r[C.ccy] || "USD"; by.set(c, (by.get(c) || 0) + (r[C.out] || 0)); }
  let best = "USD", bv = -1;
  for (const [c, v] of by) if (v > bv) { bv = v; best = c; }
  return best;
}
const tipRow = (k, v) => `<div>${k}<span>${v}</span></div>`;
async function drawIssuerBonds(r) {
  const B = await ensureBonds();
  if (ROUTE.t !== r.t) return;
  const curve = $("#curvebox"), tbl = $("#ibonds");       // Overview holds the curve, the Bonds section the table; the other is not in the DOM
  if (!curve && !tbl) return;
  if (!B) { for (const el of [curve, tbl]) if (el) el.innerHTML = '<div class="empty">bonds.json missing</div>'; return; }
  const C = B.C, rows = B.byFam.get(r.t) || [];
  /* Currency mix of the family and its main currency (most face); the government curve overlaid is that currency's
     (EUR → Bunds, GBP → gilts, CHF → Swiss Confederation, USD → Treasuries), falling back to Treasuries when curve.json
     has no curve for it. The peer line uses the European calibration for EU families (and mixed families whose face is
     mostly non-USD), the US calibration otherwise. */
  const mix = C.ccy != null ? [...rows.reduce((m, x) => { const c = x[C.ccy] || "USD"; return m.set(c, (m.get(c) || 0) + 1); }, new Map())].sort((a, b) => b[1] - a[1]) : [];
  const mc = mainCcy(rows, C), gov = CCY_GOV[mc] || CCY_GOV.USD, gp = curvePts(gov[0]), onOwn = gp.length > 1;
  const gpts = onOwn ? gp : treasuryPts(), govName = onOwn ? gov[1] : "Treasury curve", govCcy = onOwn ? mc : "USD";
  const useEU = !!D.curve?.calibration_eu && (r.mkt === "EU" || (r.mkt === "US+EU" && mc !== "USD"));
  const peer = peerLine(r.official, useEU ? D.curve.calibration_eu : D.curve?.calibration, gpts);
  const bc = $("#bcnt"); if (bc) bc.textContent = `${rows.length} bonds · ${f.money(r.out)} face${mix.length > 1 ? ` · ${mix.map(([c, n]) => `${n} ${c}`).join(", ")}` : ""} · default sort by maturity`;
  const note = $("#curvenote");
  if (note) note.textContent = `Each dot is one corporate bond (hollow = secured / pass-through paper, red = distressed). Grey line: today's ${govName} — ${govCcy} government yields${govCcy !== "USD" ? ", the family's main currency by face" : ""}. Dashed: what ${r.official_l || "same-rated"}-rated peers trade at — the ${useEU ? "European" : "US"} calibration median spread per maturity bucket, added to the curve.${mix.length > 1 ? ` Bonds in the family's other currencies (${mix.filter(([c]) => c !== govCcy).map(([c]) => c).join(", ")}) sit on their own government curves, so they plot above or below this one.` : ""}`;
  const faded = c => `color-mix(in srgb, ${c} 42%, var(--panel))`;                        // an old price: same colour, faded
  const points = rows.filter(x => x[C.kind] === "corporate" && isNum(x[C.years]) && isNum(x[C.ytw]))
    .map(x => ({ x: x[C.years], y: x[C.ytw], label: x[C.desc], hollow: C.secured != null && !!x[C.secured], color: (c => isOldPx(x) ? faded(c) : c)(x[C.distressed] ? PAL.red : PAL.blue), row: x }));
  const nOld = points.filter(p => isOldPx(p.row)).length;
  const lines = [];
  if (gpts.length) lines.push({ name: `${govName} (${govCcy})`, pts: gpts, color: PAL.muted, width: 1.4 });
  if (peer.length) lines.push({ name: `${r.official_l} peers (${useEU ? "European" : "US"} calibration median)`, pts: peer, color: PAL.amber, dash: "5 4", width: 1.4 });
  if (curve) scatterChart(curve, {
    points, lines, height: 300, xDomain: [0, Math.max(30, ...points.map(p => p.x)) * 1.04], xLabel: "years to maturity", yLabel: "YTW",
    yFmt: v => num(v, 2) + "%", xFmt: v => num(v, 0) + "y", empty: "no priced corporate bonds",
    legend: [{ name: "bond", color: PAL.blue }, { name: "secured / pass-through", color: PAL.blue, hollow: true }, { name: "distressed", color: PAL.red }, ...(nOld ? [{ name: `faded: old price (${nOld})`, color: faded(PAL.blue) }] : []), ...lines.map(l => ({ name: l.name, color: l.color, dash: l.dash }))],
    tipOf: p => { const x = p.row; return `<b>${esc(x[C.desc])}</b>` + tipRow("YTW", f.yld(x[C.ytw])) + tipRow("g-spread", f.bp(x[C.gs]) + " bp") + tipRow("price", f.px(x[C.price])) + (isOldPx(x) ? tipRow("price from", dayText(pxDay(x))) : "")
      + (C.ccy != null ? tipRow("currency · venue", `${esc(x[C.ccy] || "USD")}${C.venue != null && x[C.venue] ? " · " + esc(x[C.venue]) : ""}`) : "")
      + tipRow("S&P / Moody's", `${spLabel(x[C.snp]) ?? "—"} / ${mdLabel(x[C.moodys]) ?? "—"}`) + tipRow("outstanding", f.money(x[C.out])); },
  });
  if (!tbl) return;
  TBL.ibonds = { cols: bondCols(C, true), sort: TBL.ibonds?.sort || { k: "maturity", dir: 1 }, cf: {}, rowsAll: () => rows, rerender() {
    const el = $("#ibonds"); if (!el) return;
    const kept = applyCF(this, rows);
    el.innerHTML = cfBar("ibonds") + tableHTML(this.cols, sortRows(kept, this.cols, this.sort), { id: "ibonds", sort: this.sort, rowKey: () => null, rowCls: x => (x[C.distressed] ? "dist " : "") + "band " + bucket(x[C.official], null) });
  } };
  TBL.ibonds.rerender();
}
/* Bond columns for both the issuer table (with description link + flags) and the screener (with family).
   Column segments (2026-09-23), the Universe convention: BOND · TERMS · PRICE · RISK · SIZE · RATING. */
const BOND_SEG = {
  id: "BOND — what the paper is: description (TradingView link), family, sector, market cap and the venue it is quoted on.",
  term: "TERMS — the contract: coupon, maturity date, years to maturity and currency.",
  price: "PRICE — where it trades: clean price, 1D move, yield-to-worst and g-spread over its own currency's government curve.",
  risk: "RISK — rate and spread sensitivity: modified and Macaulay duration, convexity, DV01 and duration × spread (DTS).",
  size: "SIZE — face outstanding and today's traded volume, both USD.",
  rate: "RATING — the three agencies' bond-level ratings and the market-implied notch from the spread.",
};
function bondCols(C, issuerView) {
  const g = k => r => r[C[k]];
  const bflags = r => (r[C.distressed] ? ' <span class="fl dis">distressed</span>' : "") + (C.secured != null && r[C.secured] ? ' <span class="fl sec">secured</span>' : "") + oldTag(r);
  const link = r => C.sym != null && r[C.sym] ? String(r[C.sym]).replace(":", "-") : "FINRA-" + r[C.name];   // FINRA:ORCL… or SWB:XS…
  const ccyOf = r => (C.ccy != null && r[C.ccy]) || "USD";
  /* Outstanding hover: the native face (out_ccy in the bond's currency); `out` is already USD at today's FX. */
  const outTip = r => {
    const n = C.out_ccy != null ? r[C.out_ccy] : null, cc = ccyOf(r); if (!isNum(n)) return "";
    const fx = D.curve?.fx?.[cc];
    return cc === "USD" ? `face USD ${num(n, 0)}` : `face ${cc} ${num(n, 0)} · $ at today's FX${isNum(fx) ? ` (${num(fx, fx < 0.5 ? 4 : 3)} USD per ${cc})` : ""}`;
  };
  const isEU = r => C.mkt != null && r[C.mkt] === "EU";
  const cols = [
    { k: "desc", h: issuerView ? "Description" : "Bond", l: 1, g: 1, gate: "id", gateLabel: "Bond", gateTip: BOND_SEG.id, f: r => `<a href="https://www.tradingview.com/symbols/${esc(link(r))}/" target="_blank" rel="noopener" class="nm w" title="open on TradingView${C.isin != null && r[C.isin] ? ` · ISIN ${esc(r[C.isin])}` : ""}">${esc(r[C.desc])}</a>${bflags(r)}`, s: g("desc") },
    { k: "coupon", h: "Coupon", gate: "term", gateLabel: "Terms", gateTip: BOND_SEG.term, f: r => f.cpn(r[C.coupon]), s: g("coupon") },
    { k: "maturity", h: "Maturity", f: r => f.date(r[C.maturity]), s: g("maturity") },
    { k: "years", h: "Yrs", f: r => f.n1(r[C.years]), s: g("years") },
    ...(C.ccy != null ? [{ k: "ccy", h: "Ccy", f: r => { const c = ccyOf(r); return `<span class="ccy${c === "USD" ? " dim" : ""}">${esc(c)}</span>`; }, s: g("ccy") }] : []),
    { k: "price", h: "Price", gate: "spr", gateLabel: "Price", gateTip: BOND_SEG.price, f: r => f.px(r[C.price]), s: g("price") },
    { k: "chg", h: "1D%", f: r => signed(r[C.chg], 2), s: g("chg") },
    { k: "ytw", h: "YTW", f: r => f.yld(r[C.ytw]), s: g("ytw") },
    { k: "gs", h: "g-spread", f: r => gsCell(r[C.gs], C.gs_src != null ? r[C.gs_src] : null, C.gs_tv != null ? r[C.gs_tv] : null), s: g("gs"), tip: "bp over the bond's own currency government curve (Treasuries for USD, Bunds for EUR, gilts for GBP …), interpolated at its maturity" },
    { k: "dur", h: "Dur", gate: "risk", gateLabel: "Risk", gateTip: BOND_SEG.risk, f: r => f.n1(r[C.dur]) + (C.dur_src != null && r[C.dur_src] === "calc" ? '<span class="approx" title="rebuilt from the coupon schedule at the bond\'s yield — TradingView has no duration for this bond">≈</span>' : ""), s: g("dur") },
    ...(C.mac != null ? [
      { k: "mac", h: "Mac", f: r => f.n1(r[C.mac]), s: g("mac") },
      { k: "cvx", h: "Cvx", f: r => f.n1(r[C.cvx]), s: g("cvx") },
      { k: "dv01", h: "DV01", f: r => f.n3(r[C.dv01]), s: g("dv01") },
      { k: "dts", h: "DTS", f: r => f.int(r[C.dts]), s: g("dts") }] : []),
    { k: "out", h: "Outstanding $M", gate: "size", gateLabel: "Size", gateTip: BOND_SEG.size, f: r => { const t = outTip(r); return t ? `<span title="${esc(t)}">${f.mn(r[C.out])}</span>` : f.mn(r[C.out]); }, s: g("out") },
    { k: "vol", h: "Traded $M", f: r => isNum(r[C.vol]) ? f.mn(r[C.vol]) : isEU(r) ? '<span class="na" title="exchange quote, no traded volume">—</span>' : NA, s: g("vol") },
    { k: "snp", h: "S&P", gate: "rate", gateLabel: "Rating", gateTip: BOND_SEG.rate, f: r => chip(spLabel(r[C.snp]), r[C.snp]), s: g("snp"), fv: r => spLabel(r[C.snp]) },
    { k: "moodys", h: "Moody's", f: r => chip(mdLabel(r[C.moodys]), r[C.moodys]), s: g("moodys"), fv: r => mdLabel(r[C.moodys]) },
    { k: "fitch", h: "Fitch", f: r => chip(spLabel(r[C.fitch]), r[C.fitch]), s: g("fitch"), fv: r => spLabel(r[C.fitch]) },
    { k: "implied", h: "Implied", f: r => chip(spLabel(r[C.implied]), r[C.implied]), s: g("implied"), fv: r => spLabel(r[C.implied]) },
  ];
  const venue = C.venue != null ? [{ k: "venue", h: "Venue", l: 1, f: r => venueCell(r[C.venue]), s: g("venue") }] : [];
  if (!issuerView) cols.splice(1, 0, { k: "fam", h: "Family", l: 1, f: r => `<span class="tk">${esc(r[C.fam ?? C.prefix])}</span>`, s: g(C.fam != null ? "fam" : "prefix") }, ...sectorMcapCols(r => famRow(r, C)), ...venue);
  else cols.splice(1, 0, ...venue);
  return cols;
}

/* ================================================================ RATINGS */
const RF = { win: "90d", dir: "all", ag: "all", cross: false, q: "", sector: readSector("ratings") };
const ratSectors = () => D.actions ? sectorGroups(D.actionsJoined) : ISS.sectors;
const WIN_DAYS = { "30d": 30, "90d": 90, "1y": 365, "5y": 1826 };
const AG_CHIPS = [["all", "All agencies"], ["snp", "S&P"], ["moodys", "Moody's"], ["fitch", "Fitch"]];
function renderRatings() {
  BARS_AG = null;                                            // fresh #ratbars box: draw on first table paint
  main.innerHTML = `
    <section class="card"><h3><span id="rattitle">Rating actions by month</span> <span class="cnt">36 months · issuer-level · S&amp;P, Moody's, Fitch</span></h3>
      <p class="note">One row per issuer, agency and move. S&amp;P is reconstructed from each bond's rating trail on the scanner; Moody's and Fitch from the issuer's bond page (largest unsecured bond), so dates are those of the trail on that bond. Upgrades rise above the line, downgrades hang below; the solid base of a bar is the part that crossed the IG/HY boundary (rising stars, fallen angels). The agency filter below re-cuts the chart; hover a bar for the per-agency split.</p>
      <div id="ratbars"><div class="loading">loading actions.json…</div></div></section>
    <section class="card"><div class="ctl">${chips("win", [["30d", "30d"], ["90d", "90d"], ["1y", "1y"], ["5y", "5y"]], RF.win)}<span class="sep"></span>${chips("dir", [["all", "All"], ["down", "Downgrades"], ["up", "Upgrades"]], RF.dir)}<span class="sep"></span>${chips("ag", AG_CHIPS, RF.ag)}<span class="sep"></span>
      <label class="sw"><input type="checkbox" data-f="cross"${RF.cross ? " checked" : ""}> Crossings only</label>${listedBox()}${sectorSelect(RF, ratSectors(), "ratsec", D.actions ? "actions" : "universe")}<input type="search" data-f="q" placeholder="issuer / ticker" value="${esc(RF.q)}"><span class="count" id="ratcount"></span></div>
      <div id="rattbl"><div class="loading">loading actions.json…</div></div></section>`;
  FCTX = { state: RF, apply: renderRatingsTable };
  TBL.ratings ??= { cols: RAT_COLS, sort: { k: "date", dir: -1 }, rerender: renderRatingsTable };
  ensureActions().then(a => {
    if (ROUTE.tab !== "ratings") return;
    if (!a) { $("#rattbl").innerHTML = '<div class="empty">actions.json missing</div>'; $("#ratbars").innerHTML = ""; return; }
    renderRatingsTable();
  });
}
/* Monthly bars follow the agency filter: the pipeline's monthly[] for all agencies (per-agency split in the
   tooltip); for one agency its totals from the split columns, with its crossings counted from the 5y log. */
let BARS_AG = null;
function monthlyFor(ag) {
  const base = (D.actions.monthly || []).slice(-36);
  if (ag === "all") return base;
  const by = new Map(base.map(x => [x.month, { month: x.month, down: x[ag + "_down"] || 0, up: x[ag + "_up"] || 0, to_junk: 0, to_ig: 0 }]));
  for (const a of D.actions.rows || []) {
    const m = by.get(String(a.date).slice(0, 7)); if (!m || (a.agency || "snp") !== ag) continue;
    if (a.to_junk) m.to_junk++; if (a.to_ig) m.to_ig++;
  }
  return [...by.values()].map(m => ({ ...m, to_junk: Math.min(m.to_junk, m.down), to_ig: Math.min(m.to_ig, m.up) }));
}
function drawRatingBars() {
  const box = $("#ratbars"); if (!box || !D.actions) return;
  const ag = RF.ag, m = monthlyFor(ag);
  BARS_AG = ag;
  const t = $("#rattitle"); if (t) t.textContent = `${ag === "all" ? "Rating" : AGENCY[ag]} actions by month`;
  barChart(box, { cats: m.map(x => x.month), up: m.map(x => x.up || 0), down: m.map(x => x.down || 0), upIn: m.map(x => x.to_ig || 0), downIn: m.map(x => x.to_junk || 0),
    height: 220, catLabel: c => { const [y, mo] = c.split("-"); return MON[+mo - 1] + " " + y.slice(2); },
    tipRows: ag === "all" ? i => AG_ORDER.map(a => `<div><i style="background:${AG_COLOR[a]}"></i>${esc(AGENCY[a])}<span>${m[i][a + "_down"] || 0} ↓ · ${m[i][a + "_up"] || 0} ↑</span></div>`).join("") : null });
}
function renderRatingsTable() {
  const el = $("#rattbl"); if (!el || !D.actions) return;
  if (RF.ag !== BARS_AG) drawRatingBars();
  refreshSectorSelect("ratsec", RF, sectorGroups(D.actionsJoined), "actions");
  const cutoff = shiftDate(asOf(), -(WIN_DAYS[RF.win] || 90)), q = RF.q.trim().toLowerCase(), agName = RF.ag === "all" ? "" : AGENCY[RF.ag] + " ";
  const rows = D.actionsJoined.filter(a => a.date >= cutoff && (RF.dir === "all" || a.dir === RF.dir) && (RF.ag === "all" || a.agency === RF.ag) && (!RF.cross || a.to_junk || a.to_ig) && (!LISTED || a.listed) && (!RF.sector || sectorOf(a) === RF.sector) && (!q || a.hay.includes(q)));
  const T = TBL.ratings;
  T.rowsAll = () => rows;
  const kept = applyCF(T, rows), sorted = sortRows(kept, RAT_COLS, T.sort);
  $("#ratcount").textContent = `${num(kept.length)}${kept.length !== rows.length ? ` of ${num(rows.length)}` : ""} ${agName}actions since ${cutoff}${RF.sector ? ` · ${RF.sector}` : ""}`;
  el.innerHTML = cfBar("ratings") + (kept.length ? tableHTML(RAT_COLS, sorted, { id: "ratings", sort: T.sort }) : `<div class="empty">No ${agName}actions match — widen the window, clear a column filter, or switch “Listed only” off.</div>`);
}

/* ================================================================ UNIVERSE */
const UF = { q: "", sector: readSector("universe"), bucket: "", mkt: "", minDebt: "", dist: false, harsh: "", gov: false };
function bucketMatch(r, b) {
  switch (b) {
    case "ig": return r.ig === true;
    case "hy": return r.ig === false && isNum(r.official) && r.official > 500;
    case "nr": return r.official == null || r.official === 500;
    case "bbb": return isNum(r.official) && r.official >= 660 && r.official <= 680;
    case "split": return !!r.split;
    default: return true;
  }
}
function universeRows() {
  const q = UF.q.trim().toLowerCase(), minDebt = UF.minDebt === "" ? null : +UF.minDebt * 1e9, harsh = UF.harsh === "" ? null : +UF.harsh;
  return (D.issuers?.rows || []).filter(r =>
    (UF.gov || r.kind === "corporate") && (!LISTED || isListed(r)) && mktMatch(r.mkt, UF.mkt) && (!UF.sector || sectorOf(r) === UF.sector) && bucketMatch(r, UF.bucket)
    && (minDebt == null || (r.out || 0) >= minDebt) && (!UF.dist || r.n_dist > 0) && (harsh == null || harsh <= 0 || (isNum(r.gap) && r.gap >= harsh))
    && (!q || r.t.toLowerCase().includes(q) || (r.name || "").toLowerCase().includes(q) || (r.subs || []).some(s => (s.name || "").toLowerCase().includes(q))));
}
function renderUniverse() {
  main.innerHTML = `<section class="card"><div class="ctl">
      <input type="search" data-f="q" placeholder="ticker / issuer / sub-issuer" value="${esc(UF.q)}">
      ${sectorSelect(UF, ISS.sectors, "unisec", "universe")}
      ${chips("bucket", [["", "All ratings"], ["ig", "IG"], ["hy", "HY"], ["nr", "NR"], ["bbb", "BBB only"], ["split", "Split"]], UF.bucket)}<span class="sep"></span>
      ${chips("mkt", MKT_CHIPS, UF.mkt)}<span class="sep"></span>
      ${listedBox()}<label class="sw">min debt $B <input type="number" data-f="minDebt" min="0" step="0.5" value="${esc(UF.minDebt)}"></label>
      <label class="sw"><input type="checkbox" data-f="dist"${UF.dist ? " checked" : ""}> Distressed only</label>
      <label class="sw">market harsher by ≥ <input type="number" data-f="harsh" min="0" step="1" value="${esc(UF.harsh)}"> notches</label>
      <label class="sw"><input type="checkbox" data-f="gov"${UF.gov ? " checked" : ""}> Include agency / government</label>
      <span class="count" id="ucount"></span></div><div id="utbl"></div></section>`;
  TBL.universe ??= { cols: UNI_COLS, sort: { k: "out", dir: -1 }, shown: 150, step: 150, rerender: renderUniverseTable };
  FCTX = { state: UF, apply: () => { TBL.universe.shown = 150; renderUniverseTable(); } };
  renderUniverseTable();
}
function renderUniverseTable() {
  const el = $("#utbl"); if (!el) return;
  const T = TBL.universe;
  T.rowsAll = universeRows;                                                    // the filter menu counts against the toolbar-filtered set
  const all = sortRows(applyCF(T, universeRows()), UNI_COLS, T.sort), rows = all.slice(0, T.shown);
  const eu = all.reduce((n, r) => n + (r.mkt === "EU" || r.mkt === "US+EU" ? 1 : 0), 0);
  $("#ucount").textContent = `${num(all.length)} families${LISTED ? " (listed)" : ""}${UF.sector ? ` · ${UF.sector}` : ""}${eu ? ` · ${num(eu)} with European listings` : ""}`;
  el.innerHTML = cfBar("universe") + (rows.length ? tableHTML(UNI_COLS, rows, { id: "universe", sort: T.sort }) : '<div class="empty">No families match these filters.</div>') + moreBtn("universe", all.length, rows.length, T.step);
}

/* ================================================================ BONDS (screener) */
const BF = { q: "", kind: "corporate", mkt: "", bucket: "", yMin: "", yMax: "", minGs: "", maxPx: "", dist: false, minVol: "", exSec: false, sector: readSector("bonds") };
const MKT_CHIPS_B = [["", "All markets", "Every bond: US FINRA prints and European exchange listings."], ["US", "US", "Bonds printed on FINRA/TRACE (USD, ~4 hours delayed)."], ["EU", "Europe", "Bonds listed on European exchanges (EUR, GBP, CHF …; last session's price, no traded volume)."]];
function bondBucket(code, b) {
  switch (b) {
    case "ig": return isNum(code) && code >= 660;
    case "hy": return isNum(code) && code > 500 && code < 660;
    case "nr": return code == null || code === 500;
    case "bbb": return isNum(code) && code >= 660 && code <= 680;
    case "bb": return isNum(code) && code >= 630 && code <= 650;
    case "b": return isNum(code) && code >= 600 && code <= 620;
    case "ccc": return isNum(code) && code > 500 && code < 600;
    default: return true;
  }
}
function bondRows() {
  const B = D.bonds, C = B.C, q = BF.q.trim().toLowerCase(), n = v => v === "" || v == null ? null : +v;
  const yMin = n(BF.yMin), yMax = n(BF.yMax), minGs = n(BF.minGs), maxPx = n(BF.maxPx), minVol = n(BF.minVol);
  const out = [];
  for (const r of B.rows) {
    if (BF.kind && r[C.kind] !== BF.kind) continue;
    if (BF.mkt && C.mkt != null && r[C.mkt] !== BF.mkt) continue;
    if (BF.bucket && !bondBucket(r[C.official], BF.bucket)) continue;
    if (yMin != null && !(r[C.years] >= yMin)) continue;
    if (yMax != null && !(r[C.years] <= yMax)) continue;
    if (minGs != null && !(r[C.gs] >= minGs)) continue;
    if (maxPx != null && !(r[C.price] <= maxPx)) continue;
    if (BF.dist && !r[C.distressed]) continue;
    if (minVol != null && !(r[C.vol] >= minVol * 1e6)) continue;
    if (BF.exSec && C.secured != null && r[C.secured]) continue;
    if (BF.sector && sectorOf(famRow(r, C)) !== BF.sector) continue;
    if (q && !(String(r[C.desc]).toLowerCase().includes(q) || String(r[C.issuer]).toLowerCase().includes(q) || String(r[C.fam ?? C.prefix]).toLowerCase() === q)) continue;
    out.push(r);
  }
  return out;
}
function renderBonds() {
  main.innerHTML = `<section class="card"><div class="ctl">
      <input type="search" data-f="q" placeholder="issuer / description / family" value="${esc(BF.q)}">
      ${sectorSelect(BF, TBL.bonds?.secs || ISS.sectors, "bsec", TBL.bonds ? "bonds" : "universe")}
      ${chips("kind", [["corporate", "Corporate"], ["government", "Government"], ["", "All"]], BF.kind)}<span class="sep"></span>
      ${chips("mkt", MKT_CHIPS_B, BF.mkt)}<span class="sep"></span>
      ${chips("bucket", [["", "All ratings"], ["ig", "IG"], ["hy", "HY"], ["bbb", "BBB"], ["bb", "BB"], ["b", "B"], ["ccc", "CCC−"], ["nr", "NR"]], BF.bucket)}<span class="sep"></span>
      <label class="sw">maturity <input type="number" data-f="yMin" min="0" step="1" placeholder="min y" value="${esc(BF.yMin)}"> – <input type="number" data-f="yMax" min="0" step="1" placeholder="max y" value="${esc(BF.yMax)}"></label>
      <label class="sw">min spread bp <input type="number" data-f="minGs" step="25" value="${esc(BF.minGs)}"></label>
      <label class="sw">max price <input type="number" data-f="maxPx" step="5" value="${esc(BF.maxPx)}"></label>
      <label class="sw">min traded $M <input type="number" data-f="minVol" min="0" step="1" value="${esc(BF.minVol)}"></label>
      <label class="sw"><input type="checkbox" data-f="dist"${BF.dist ? " checked" : ""}> Distressed only</label>
      <label class="sw"><input type="checkbox" data-f="exSec"${BF.exSec ? " checked" : ""}> Exclude secured</label>
      <span class="count" id="bcount"></span></div>
    <div id="btbl"><div class="loading">loading bonds.json (10 MB) — parsed once, then filtered in memory…</div></div></section>`;
  FCTX = { state: BF, apply: () => { if (TBL.bonds) { TBL.bonds.shown = 300; renderBondsTable(); } } };
  ensureBonds().then(B => {
    if (ROUTE.tab !== "bonds" || !$("#btbl")) return;
    if (!B) { $("#btbl").innerHTML = '<div class="empty">bonds.json missing — run pipeline/build.py.</div>'; return; }
    TBL.bonds ??= { cols: bondCols(B.C, false), sort: { k: "vol", dir: -1 }, shown: 300, step: 300, rerender: renderBondsTable, secs: sectorGroups([...B.byFam.keys()].map(t => ISS.byT.get(t))) };
    renderBondsTable();
  });
}
function renderBondsTable() {
  const el = $("#btbl"); if (!el || !D.bonds) return;
  refreshSectorSelect("bsec", BF, TBL.bonds.secs, "bonds");
  const T = TBL.bonds, C = D.bonds.C;
  T.rowsAll = bondRows;
  const all = sortRows(applyCF(T, bondRows()), T.cols, T.sort), rows = all.slice(0, T.shown);
  const nEU = C.mkt != null ? all.reduce((n, r) => n + (r[C.mkt] === "EU" ? 1 : 0), 0) : 0, nUS = all.length - nEU;
  const parts = [nUS ? `${num(nUS)} US` : "", nEU ? `${num(nEU)} European` : ""].filter(Boolean), nOld = all.reduce((n, r) => n + isOldPx(r), 0);
  $("#bcount").textContent = `${parts.length ? parts.join(" + ") + " bonds" : "0 bonds"}${BF.sector ? ` · ${BF.sector}` : ""} · of ${num(D.bonds.rows.length)}${nOld ? ` · ${num(nOld)} with an old price` : ""}`;
  el.innerHTML = cfBar("bonds") + (rows.length ? tableHTML(T.cols, rows, { id: "bonds", sort: T.sort, rowKey: r => r[C.fam ?? C.prefix], rowCls: r => (r[C.distressed] ? "dist " : "") + "band " + bucket(r[C.official], null) })
    : '<div class="empty">No bonds match these filters.</div>') + moreBtn("bonds", all.length, rows.length, T.step);
}

/* ================================================================ CURVE */
const ETF_ORDER = ["LQD", "HYG", "JNK", "TLT", "MOVE"];
/* Calibration table: US (FINRA bonds over Treasuries) or Europe (exchange-listed bonds over each currency's own curve). */
const CF = { cal: "us" };
const CAL_CHIPS = [["us", "US", "US FINRA bonds: median g-spreads over Treasuries by official notch and maturity bucket — what US implied ratings are read from."],
  ["eu", "Europe", "European exchange-listed bonds: median g-spreads over each currency's own government curve (Bunds, gilts, Swiss Confederation …), calibrated within the European set — what European implied ratings are read from."]];
function calTableHTML(cal, buckets0, setName) {
  const buckets = [...(buckets0 || []), "all"].filter(b => cal?.[b]);
  if (!buckets.length) return '<div class="empty">no calibration table in curve.json</div>';
  const codes = CODES.filter(k => k >= 580 && buckets.some(b => cal[b][String(k)]));
  const maxMed = Math.max(1, ...codes.flatMap(k => buckets.map(b => cal[b][String(k)]?.median || 0)));
  const calRows = codes.map(k => `<tr><td class="l">${chip(spLabel(k), k)} <span class="dim">${esc(mdLabel(k))}</span></td>${buckets.map(b => {
    const x = cal[b][String(k)];
    if (!x || !isNum(x.median)) return `<td class="na">—</td>`;
    const a = 3 + 34 * Math.log1p(Math.max(0, x.median)) / Math.log1p(maxMed);
    return `<td class="t" style="background:color-mix(in srgb,var(--amber) ${a.toFixed(0)}%,transparent)" title="p25 ${f.bp(x.p25)} · p75 ${f.bp(x.p75)}${isNum(x.median_mono) && x.median_mono !== x.median ? ` · monotone ${f.bp(x.median_mono)}` : ""}">${f.bp(x.median)}<small>n ${num(x.n || 0)}</small></td>`;
  }).join("")}</tr>`).join("");
  return `<div class="wrap"><table class="cal"><thead><tr><th class="l nosort" title="${esc(TIP_H["Rating"])}">Rating</th>${buckets.map(b => `<th class="nosort" title="Median g-spread (bp) of ${esc(setName)} with this rating maturing in ${esc(b)}; the small number is how many bonds.">${esc(b)}</th>`).join("")}</tr></thead><tbody>${calRows}</tbody></table></div>`;
}
function renderCalTable() {
  const c = D.curve, box = $("#calbox"); if (!c || !box) return;
  const eu = CF.cal === "eu" && !!c.calibration_eu;
  const calHTML = calTableHTML(eu ? c.calibration_eu : c.calibration, c.buckets, eu ? "European exchange-listed unsecured bonds (spread over their own currency's government curve)" : "unsecured FINRA bonds");
  /* secondary views (Curves · Heat map · 3D, web/bond_views.js, 2026-10-23): it mounts the table above as the primary or returns false */
  if (!window.BondViews?.cal?.(box, { html: calHTML, cal: eu ? c.calibration_eu : c.calibration, buckets: c.buckets, eu, spLabel, codes: CODES })) box.innerHTML = calHTML;
  const n = $("#calnote");
  if (n) n.textContent = eu
    ? "European exchange-listed bonds: outstanding-weighted medians of g-spreads over each bond's own currency government curve (Bunds, gilts, Swiss Confederation …), by official notch and maturity bucket, calibrated within the European set; European implied ratings are read from this table. Hover a cell for the interquartile range."
    : "Outstanding-weighted medians of rated FINRA bonds by official notch and maturity bucket; this table is what the market-implied rating is read from (bucket-matched). Hover a cell for the interquartile range.";
}
function renderCurve() {
  const c = D.curve;
  if (!c) { main.innerHTML = '<div class="empty pad">curve.json is missing — run pipeline/build.py.</div>'; return; }
  const tr = c.treasury || {};
  const pts = TENORS.map(([k, l, yrs], i) => isNum(tr[k]?.y) ? { i, k, l, yrs, y: tr[k].y, chg: tr[k].chg_bp, desc: tr[k].desc } : null).filter(Boolean);
  const tenorRows = pts.map(p => `<tr><td class="l">${p.l}<span class="dim"> · ${esc(p.k)}</span></td><td>${f.yld(p.y)}</td><td>${signed(p.chg, 1, " bp")}</td></tr>`).join("");
  const etfs = ETF_ORDER.map(s => { const k = Object.keys(c.etfs || {}).find(x => x.endsWith(":" + s)); const e = k && c.etfs[k]; return e ? { s, k, ...e } : null; }).filter(Boolean);
  const etfHTML = etfs.map(e => `<div class="etf" title="${esc(ETF_TIP[e.s] || "")}"><div class="s"><span>${e.s}<span class="dim"> ${esc(e.k.split(":")[0])}</span></span><span class="px">${f.px(e.close)}</span></div>
    <div class="r">${[["1D", e.chg], ["1W", e.w], ["1M", e.m1], ["YTD", e.ytd], ["1Y", e.y1]].map(([l, v]) => `<div><small>${l}</small>${signed(v)}</div>`).join("")}</div></div>`).join("");
  /* Government curves by currency (curve.json `curves`, TVC names) — the curves European bonds' spreads are read over — plus the FX line. */
  const cv = c.curves || {}, TEN4 = [["02Y", "2Y"], ["05Y", "5Y"], ["10Y", "10Y"], ["30Y", "30Y"]];
  const benchRows = CURVE_ROWS.map(([cc, , name, ccy]) => {
    const vals = TEN4.map(([suf]) => cc === "US" && isNum(tr["US" + suf]?.y) ? tr["US" + suf].y : cv[cc + suf]);
    if (!vals.some(isNum)) return "";
    return `<tr><td class="l" title="${esc(`${name} — ${ccy} government benchmarks, TradingView TVC:${cc}02Y … ${cc}30Y${cc === "US" ? " (reference: the curve above)" : ""}`)}"><span class="mk">${cc}</span> <span class="dim">${esc(name)} · ${ccy}</span></td>${vals.map(v => `<td>${f.yld(v)}</td>`).join("")}</tr>`;
  }).join("");
  const fx = Object.entries(c.fx || {}).filter(([k, v]) => k !== "USD" && isNum(v));
  const fxLine = fx.length ? `<p class="note fx" title="USD per unit of each currency at build time — the rate every $ column (outstanding, debt, distressed face) of a non-USD bond is converted at; hover an Outstanding cell for the native face.">FX at build, USD per unit: ${fx.map(([k, v]) => `<b>${esc(k)}</b> ${num(v, v < 0.5 ? 4 : 3)}`).join(" · ")}</p>` : "";
  main.innerHTML = `
    <div class="grid g2">
      <section class="card"><h3>Treasury curve <span class="cnt">as of ${esc(asOf())}</span></h3><div id="tsybox"></div></section>
      <section class="card"><h3>Tenors <span class="cnt">yield · 1D change</span></h3><div class="wrap" style="max-height:320px"><table><thead><tr><th class="l nosort" title="${esc(TIP_H["Tenor"])}">Tenor</th><th class="nosort" title="${esc(TIP_H["Yield"])}">Yield</th><th class="nosort" title="One-day change in the yield, bp.">1D</th></tr></thead><tbody>${tenorRows}</tbody></table></div></section>
    </div>
    <div class="grid g2">
      <section class="card"><h3>Government curves by currency <span class="cnt">benchmark yields · %</span></h3>
        <p class="note">The curves European bonds' g-spreads are read over — each bond against its own currency's government benchmark; the US row is the Treasury curve above, for reference.</p>
        ${benchRows ? `<div class="wrap"><table class="bench"><thead><tr><th class="l nosort" title="${esc(TIP_H["Curve"])}">Curve</th>${TEN4.map(([, l]) => `<th class="nosort" title="${esc(TIP_H[l])}">${l}</th>`).join("")}</tr></thead><tbody>${benchRows}</tbody></table></div>` : '<div class="empty">no government curves in curve.json</div>'}${fxLine}</section>
      <section class="card"><h3>Credit ETFs <span class="cnt">close · % changes</span></h3><div class="etfs">${etfHTML || '<span class="mut">no ETF data</span>'}</div></section>
    </div>
    <section class="card"><h3>What each rating trades at today <span class="cnt">median g-spread, bp · n bonds</span><span class="calsw">${chips("cal", CAL_CHIPS, c.calibration_eu ? CF.cal : "us")}</span></h3>
      <p class="note" id="calnote"></p>
      <div id="calbox"></div></section>`;
  FCTX = { state: CF, apply: renderCalTable };
  renderCalTable();
  const tsyDraw = box => scatterChart(box, {
    points: pts.map(p => ({ x: p.i, y: p.y, label: p.l, p, color: PAL.blue, r: 4 })),
    lines: [{ name: "Treasury curve", pts: pts.map(p => [p.i, p.y]), color: PAL.blue, width: 1.6 }],
    xTicks: pts.map(p => ({ v: p.i, label: p.l })), xDomain: [-0.5, pts.length - 0.5], yFmt: v => num(v, 2) + "%", height: 260, xLabel: "tenor",
    tipOf: q => `<b>${esc(q.p.desc || q.p.k)}</b>` + tipRow("yield", f.yld(q.p.y)) + tipRow("1D", signed(q.p.chg, 1, " bp")),
  });
  /* secondary views (web/bond_views.js, 2026-10-23): Treasury curve through time + government curves; false = draw the primary only */
  if (!window.BondViews?.curveTab?.({ tsy: $("#tsybox"), tsyDraw, curve: c, rows: CURVE_ROWS, bench: main.querySelector("table.bench") })) tsyDraw($("#tsybox"));
}

/* ================================================================ ABOUT */
function renderAbout() {
  const m = D.home?.meta || D.issuers?.meta || {};
  const src = (m.sources || []).map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>${s.retrieved ? ` <span class="dim">retrieved ${esc(s.retrieved)}</span>` : ""}</li>`).join("");
  const st = D.status;
  const scale = CODES.map(k => `<span class="rc ${bucket(k)}" title="code ${k}">${esc(SP_L[k])} / ${esc(MD_L[k])}</span>`).join("");
  main.innerHTML = guideHTML(D.curve?.calibration?.["3-7y"], "3–7y") + issuerGuideHTML() + `<section class="card about">
    <h3>Sources and delays</h3><ul>${src || "<li>see meta.sources</li>"}</ul>
    <p class="note">US bond prices are the middle of the bid and ask, taken once each session in the New York morning; the header badge shows that session. Where there is no two-sided quote, the price is the bond's last trade on its own date${st?.us ? ` (${num(st.us.trades)} of ${num(st.us.n)} bonds now)` : ""}, or the bid alone when no recent trade is higher. Stock fields come from the TradingView stock screener at build time. ${st ? `Last build: ${esc(st.generated || "")} — ${num(st.bonds || 0)} bonds, ${num(st.issuers || 0)} families, ${num(st.actions || 0)} rating actions, ${st.secs ?? "?"} s.` : ""}</p>
    <h3>European listings</h3>
    <p class="note">Next to the FINRA tape sit the exchange-listed bonds of the cockpit's European issuers — Stuttgart (SWB), Frankfurt (FWB), Luxembourg (LUXSE), Düsseldorf, Munich, gettex, Tradegate, Hamburg, SIX, Euronext, LSE and Vienna — the list and terms from the same TradingView bond screener, the prices and yields from TradingView's quote feed: each listing's last finished session${st?.eu_as_of ? ` (now ${esc(st.eu_as_of)})` : ""}, without traded volume, so a European family's 1D bond move is outstanding-weighted (“—” in the Traded column). Issuers are joined by name to the cockpit's European universe: a family with no FINRA paper is keyed by its cockpit symbol (SIE.DE, TTE.PA), a family that also prints on TRACE keeps its FINRA key (HBC, DXSCF). Covered bonds count as secured. A bond with no price for more than 5 days keeps its last one, tagged “old price”. Each bond's g-spread is over its own currency's government curve on the day of its price (Bunds for EUR, gilts for GBP, Swiss Confederation for CHF …), the European set has its own calibration table (Curve tab), and $ columns convert face at the build's FX rates — the native face is on hover.</p>
    <h3>Definitions</h3><dl>
      <dt>g-spread</dt><dd>Bond yield minus the interpolated government yield at the same maturity on the day of the bond's price, in basis points (bp, 1/100 of a percent). Where TradingView has no figure, or one more than 75 bp away from YTW − curve, the pipeline's own value is used and marked ≈.</dd>
      <dt>z-spread</dt><dd>The constant spread over the whole Treasury zero curve that reprices the bond; close to the g-spread for bullet bonds.</dd>
      <dt>YTW</dt><dd>Yield-to-worst: the lowest yield across the bond's call and maturity dates at today's price. A dash means the source gives none, mostly on floating-rate notes and perpetuals.</dd>
      <dt>Distressed</dt><dd>A bond at ≥1,000 bp over Treasuries or ≥10% YTW. A low price alone is not distress — a 2.5% coupon 2050 bond at 55 is a rates artefact.</dd>
      <dt>Market-implied rating</dt><dd>The notch whose calibration median spread (same maturity bucket) is nearest each bond's spread, aggregated per family weighted by outstanding face, over unsecured priced bonds only. Gap = official − implied: ▼2 means the market prices the issuer two notches harsher than the agencies.</dd>
      <dt>Official rating</dt><dd>The harshest of S&amp;P, Moody's and Fitch at issuer level (their labels differ: BBB- = Baa3). Split-rated families are flagged.</dd>
      <dt>Family vs sub-issuer</dt><dd>A family is one FINRA ticker prefix (ORCL) or, for a European issuer with no FINRA paper, its cockpit stock symbol (SIE.DE); sub-issuers are the legal entities that issued (Oracle Corp., a finance subsidiary, an acquired company's old paper). A key with a slash (GE/ELECTRIC) is a family split off a FINRA root that unrelated companies share; ↔ siblings share one stock.</dd>
      <dt>Secured / EETC</dt><dd>Pass-through certificates, equipment trusts and other secured paper trade on collateral, not on the issuer's credit, so they are hollow on the curve chart and excluded from the implied rating.</dd>
      <dt>Rating codes</dt><dd>10 per notch, S&amp;P / Moody's: <span class="scale">${scale}</span></dd>
    </dl>
    <h3>Caveats</h3><ul>
      <li>S&amp;P history is reconstructed from each bond's rating trail on the scanner; Moody's and Fitch histories are read from each issuer's bond page (its largest unsecured bond, refreshed when the scanner's current code moves), so action dates are those of the trail on that bond, not the agency's press release.</li>
      <li>Moody's history is the current rating with its effective date only — TradingView's bond pages carry no earlier Moody's levels — so every Moody's trail is one point today and Moody's actions accumulate from here on; Fitch pages do carry a dated trail.</li>
      <li>Prints can be stale: a bond that last traded weeks ago still shows its last price and the spread computed from it.</li>
      <li>Ratings are issue-level where an issue rating exists; subordinated or guaranteed paper can differ from the issuer rating.</li>
      <li>Negative spreads are tender offers, M&amp;A make-whole situations or bad prints, not free money.</li>
      <li>US families are matched to a stock by ticker on NYSE/NASDAQ/AMEX, European families by name to the cockpit's European universe; unmatched families show as unlisted even when the parent trades elsewhere. LSE stocks quote in pence.</li>
    </ul></section>`;
}

/* ---------------------------------------------------------------- boot */
async function boot() {
  applyTheme(readTheme());
  $("#themeBtn").addEventListener("click", () => applyTheme(THEMES[(THEMES.indexOf(readTheme()) + 1) % THEMES.length]));
  $("#nav").addEventListener("click", e => { const b = e.target.closest("button[data-tab]"); if (b) go(b.dataset.tab === "issuer" && lastIssuer ? issuerHash(lastIssuer) : "#tab=" + b.dataset.tab); });
  document.addEventListener("keydown", e => { if (e.key === "/" && !/input|textarea|select/i.test(e.target.tagName)) { e.preventDefault(); $("#q").focus(); } });
  const [home, issuers, curve, status, hidx] = await Promise.all([getJSON("home.json"), getJSON("issuers.json"), getJSON("curve.json"), getJSON("run_status.json"), getJSON("hist/_index.json")]);
  Object.assign(D, { home, issuers, curve, status, histIndex: hidx });
  indexIssuers();
  paintBadges();
  wireSearch($("#q"), $("#sr"));
  window.addEventListener("hashchange", route);
  // screener tables fill the viewport instead of stopping at 70vh with dead space below (2026-09-23)
  new MutationObserver(fitWraps).observe(main, { childList: true, subtree: true });
  window.addEventListener("resize", () => setTimeout(() => { document.querySelectorAll("main .wrap[data-fit]").forEach(w => delete w.dataset.fit); fitWraps(); }, 50));
  window.addEventListener("resize", debounce(() => { if (["issuer", "ratings", "curve"].includes(ROUTE.tab)) render(); }, 250));
  route();
}
boot();
