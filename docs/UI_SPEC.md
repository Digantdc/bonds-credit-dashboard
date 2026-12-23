# Bonds & Credit dashboard — UI spec (v1)

Sibling of the Trading Cockpit (sp500-dashboard, localhost:8799) and the Nation Tracker (sg-nation-tracker,
localhost:8800). Served by pipeline/serve.py on **http://localhost:8802** (launchd, KeepAlive). Static files only:
`web/index.html`, `web/app.js` (ES module), `web/charts.js`, `web/styles.css`, data in `web/data/*.json`.
No external libraries. Own SVG charts. Light theme default, dark via `prefers-color-scheme` and a
`data-theme` toggle stored in `localStorage["bonds-theme"]` (same pattern as the nation tracker).

## Purpose (verdict-first, per the owner's standing rule)
"Look at the stock, then look at its bonds." Every issuer's bonds (price, yield, spread, ratings, rating
actions) read next to its listed stock. Home leads with a verdict and ranked shortlists the reader can act on;
detail lives behind clicks.

## Data files (all carry `meta {tab, generated, as_of, sources[], notes[]}`)
- `home.json`: `verdict` (string), `state` (tight|normal|wide|stressed), `trend`, `kpis[]` ({label, value, unit,
  delta, dunit, note}), `curve{US02Y:{y,chg_bp,desc}...}`, `etfs{"AMEX:HYG":{close,chg,w,m1,ytd,y1}...}`,
  `boards[]` ({id, title, why, rows[]}), `attention[]` (tickers).
  Board row keys: t (family ticker), name, stock ("NYSE:ORCL" or null), st_chg, st_m1, st_ytd, st_y1 (stock %),
  mcap, official_l, snp_l, moodys_l, fitch_l, implied_l, gap (official − implied notches; +2 = market prices
  it 2 notches WORSE), gs_w (outstanding-weighted g-spread bp), gs_10y, px_w, px_min, ytw_w (%), out ($ face),
  n (bonds), chg_v (volume-weighted 1D price %), vol ($ traded), n_dist, out_dist, sector (TradingView), sector_ck
  (cockpit sector axis, null outside the cockpit universe), market_ck (cockpit market name), industry, mcap (USD).
  Action rows (downgrades/upgrades boards) add: date, issuer (the sub-issuer named in the rating), from_l,
  to_l, notches, to_junk, to_ig, default.
- `issuers.json`: `rows[]` one per family: t, name, kind (corporate|government), n, n_corp, subs[{name,out}],
  n_subs, out, px_w, px_min, px_min_bond, ytw_w, gs_w, gs_5y, gs_10y, gs_max, gs_max_bond, dur_w, mac_w, cvx_w, dts_w (weighted duration × spread), dv01_usd (USD per 1 bp), px_rates_w / px_credit_w
  (rates and credit parts of the weighted price: 100 + px_rates_w + px_credit_w; docs/DATA_NOTES.md §Duration), chg_v, vol,
  n_dist, out_dist, snp/moodys/fitch (codes), snp_l/moodys_l/fitch_l, official, official_l, agency, worst, best,
  ig, split, junk_dist (notches above BB+; 0 = BB+, negative = deeper junk), implied, implied_l, gap,
  last_action{date,from_l,to_l,dir,notches}, n_actions, down_90, up_90, stock{sym,name,close,chg,w,m1,m3,m6,ytd,
  y1,mcap,hi52,lo52,sector,industry} or null, sector (TradingView), sector_ck / market_ck (the cockpit's own sector
  axis and market name when the family's stock is in the cockpit universe, else null), ck (cockpit symbol or null),
  industry, country, bench (TV symbol of the benchmark bond),
  bench_desc, mat_min, mat_max, snp_hist / moodys_hist / fitch_hist [{date,code}] (issuer-level trails per agency),
  last_by {snp|moodys|fitch: action} (latest action per agency), listed (bool),
  mkt ("US" | "EU" | "US+EU"), ccys[] (currencies of the family's bonds), chg_w ("volume" | "outstanding":
  how the 1D move is weighted), siblings[] (other family keys sharing the same stock), n_gs (unsecured priced bonds behind the implied
  rating), gs_w_1w/gs_w_1m/px_w_1w/px_w_1m (null until history accrues).
  Family keys: a FINRA symbol root ("ORCL") when the root's issuers relate to one stock; unrelated issuers
  under a reused root are split off as ROOT/WORD ("CG/IMAGES" = Getty Images under the Carlyle root).
- `bonds.json`: columnar `cols[]` + `rows[][]` (~24k rows; load lazily): sym, name, desc, prefix, issuer, kind,
  price, chg, vol, coupon, maturity, years, ytm, ytw, gs, zs, dur, mac, dur_src ("tv" | "calc" = rebuilt from the coupon
  schedule), cvx (years²), acc (accrued, points), dv01 (points per bp), dts (dur × spread), px_rates, px_credit, out, cusip, sector, industry, country, snp,
  moodys, fitch, official, worst, implied, distressed, secured (bool: pass-through/EETC/trust paper),
  mkt ("US" FINRA/TRACE | "EU" European venue), venue (FINRA | SWB | FWB | LUXSE …), ccy (USD/EUR/GBP/CHF …),
  out_ccy (face in the bond's currency; `out` is USD), gs_tv (TradingView's raw g-spread), gs_src ("tv" | "own" — "own" = YTW minus the Treasury curve, used when
  TradingView's value disagrees by >75 bp), ath, atl. `fam` (family key) joins a bond to issuers.json `t`.
  Plus `rating_sp` and `rating_moodys` code→label maps (codes are strings "750".."500").
- `actions.json`: `rows[]` (5y log: date, prefix, fam, issuer, agency (snp|moodys|fitch), from, to, from_l, to_l
  (agency spelling), notches, dir, to_junk, to_ig, default, outlook) + `monthly[]` ({month, down, up, to_junk,
  to_ig, snp_down, snp_up, moodys_down, moodys_up, fitch_down, fitch_up}, 36 months) + n_total.
- `curve.json`: `treasury{US01MY..US30Y:{y,chg_bp,desc}}`, `etfs`, `calibration{bucket:{code:{median,p25,p75,n,
  median_mono}}}` (US), `calibration_eu` (same shape, European bonds), `curves{DE02Y: 3.18, GB10Y: 5.24, CH10Y …}`
  (government yields by currency), `fx{EUR: 1.14, GBP: 1.33 …}` (USD per unit), buckets ["1-3y","3-7y","7-15y","15-30y"] (+ "all").
- `hist/_index.json` {as_of, tickers[]}; `hist/<T>.json` {t, as_of, bond{sym,desc,price[[date,px]],
  ytw[[date,y]]}, stock{sym, close[[date,c]]}|null}; `hist/_us10y.json` {y[[date,y]]}.
- `run_status.json` {generated, as_of, bonds, issuers, actions, secs}.

Rating codes: 10 per notch, 750 AAA/Aaa, 740 AA+, 730 AA, 720 AA-, 710 A+, 700 A, 690 A-, 680 BBB+, 670 BBB,
660 BBB- (last IG), 650 BB+, 640 BB, 630 BB-, 620 B+, 610 B, 600 B-, 590 CCC+, 580 CCC, 570 CCC-, 560 CC,
550 C, 540 SD, 530 D, 500 NR.

## Layout
Header: brand "Bonds & Credit" + tagline "every issuer's bonds, read next to its stock"; a global search
box (typeahead over issuers: ticker, name, sub-issuer names; Enter/click opens the Issuer tab); badges:
`as of <as_of> (TRACE session)`, `built <generated local time>`, `4h-delayed prints`; theme button.
Warn badge (amber) when as_of is older than 3 calendar days.
Nav tabs: Home · Issuer · Ratings · Universe · Bonds · Curve · About. Deep links: `#tab=ratings`,
`#issuer=ORCL` (Issuer page, Overview section), `#issuer=ORCL&sec=peers` / `&sec=bonds` (its Peers / Bonds section).

### Home
1. Verdict card: `home.verdict` verbatim, state pill coloured (tight green, normal neutral, wide amber,
   stressed red), one line of method from meta.notes.
2. KPI tiles (label, value with unit, delta coloured, note small).
3. "Listed only" toggle (default ON): boards show only rows with `stock` non-null; the count of hidden rows
   is shown in the board header. Persist in localStorage. Beside it a sector `<select>` ("All sectors" default;
   options = the sectors present on the boards, cockpit axis first, then TradingView sectors of families outside
   the cockpit) filters every board; the header adds "· N hidden by sector" and the choice persists in
   `localStorage["bonds-sector-home"]` (Ratings / Universe / Bonds keep their own `bonds-sector-<tab>`).
4. Boards in the order given by home.json. Each: title, why-line (muted), table. Columns per board:
   - issuer boards: Ticker · Issuer · Sector · Mkt cap · Price · Stock (ticker) · Official · Implied · Gap · Spread (bp) ·
     10y (bp) · Wtd px · Min px · YTW · Debt ($B) · Bonds · 1D bond move · Traded ($M) · Stock 1D · 1M · 1Y
   - action boards: Date · Issuer (sub-issuer, family ticker) · Sector · Mkt cap · From → To · Notches · Flags
     (Fallen angel / Rising star / Default chips) · Official now · Implied · Spread · Debt · Stock 1D · 1M
   Sector and Mkt cap are one shared column pair (app.js `sectorMcapCols`) used by every issuer-keyed table: Sector =
   `sector_ck || sector` as a short muted label (Info Tech, Cons Disc, Comm Svcs …; the full name, its source —
   cockpit axis or TradingView —, the industry and the cockpit market on hover), Mkt cap = the stock's market cap
   ($B one decimal, $M below $1B; mono, right-aligned, numeric sort).
   Row click → Issuer tab. Rating chips coloured by bucket: AAA–AA cool green, A blue, BBB amber-grey, BB
   orange, B red, CCC and below deep red, NR grey. Gap shown as "▼2" (market harsher, red) / "▲2" (market
   kinder, green) / "=".
   Keep colour restrained: signed numbers tinted, not whole cells (the owner rejected walls of colour).

### Issuer
Search or `#issuer=T`. The header (1) and stock strip (2) always show; under them a three-way toggle
(`.ctl.isec`, chips with hover definitions) picks ONE section, and only that section is rendered (the others are
not in the DOM): **Overview** (3, 4, 6 below — ratings, actions, bond-vs-stock chart, issuer curve; the default),
**Peers** (5) or **Bonds** (7). The hash carries the choice (`#issuer=T&sec=peers|bonds`; a bare `#issuer=T`, the
cockpit's "Bonds ↗" link, is Overview) and the section last shown is remembered in `localStorage["bonds-isec"]`,
so opening another issuer from a row, the search box, a sibling chip or the Issuer nav tab (`issuerHash(t)`) keeps
it. `drawIssuerBonds` draws whichever of the curve (Overview) / bond table (Bonds) is present. Sections:
1. Header: name, family ticker, a market chip "EU · EUR GBP USD" (`mkt` + `ccys`, weighting note on hover),
   sub-issuers (chips with $B), sector/industry/country, the family's DV01 in dollars per bp (dv01_usd, hover
   definition), links to the TradingView stock page
   (`https://www.tradingview.com/symbols/<EXCH>-<TICKER>/`, XETR-SIE / EURONEXT-TTE work the same) and the
   benchmark bond page (`https://www.tradingview.com/symbols/<bench with ":" → "-">/`, FINRA-… or SWB-XS…).
2. Stock strip: close, 1D, 1W, 1M, 3M, 6M, YTD, 1Y, market cap, 52w range bar. If no stock: "unlisted /
   not matched" note.
3. Ratings panel: S&P / Moody's / Fitch chips; "junk distance" sentence ("BBB-: one notch above junk");
   split-rating flag; market-implied rating + gap sentence ("Market prices Oracle like BB+, 1 notch below
   S&P's BBB-, on a weighted g-spread of 188 bp"); last S&P action; S&P history as a step chart (date × notch,
   from `snp_hist`) with downgrade/upgrade markers.
4. "Bond vs stock" chart (from hist/<T>.json when present): benchmark bond price (left axis) and stock close
   (right axis), ~1 year, with the 10y Treasury yield as a faint third line if `_us10y.json` exists. Caption
   names the benchmark bond. If no history yet: "history seeding — run pipeline/history.py".
5. Peers (comp table, 2026-09-23): peer-cut chips `Industry · Sector · Same rating` (each with its member
   count) + a "Similar size only" switch (default on: debt within ⅕–5× the issuer's). Default cut = industry
   when it holds ≥3 members, else sector, else rating; the size gate falls back to off when no cut holds 3.
   Gates to join a set: corporate, ≥3 unsecured priced bonds, ≥$1B debt, an implied rating. Same-company
   families (US + European stacks, FINRA root splits) are collapsed by normalised name to the larger stack
   (`twin` on the survivor, shown in the name hover); self's twin is always dropped. Capped at the largest 40
   by debt. A ranked plain-English verdict line above the table (rank on weighted spread, the duration-neutral
   10y comparison with the Dur explanation, rating vs market and how many peers trade harsher than rated, then
   the price split — “Weighted price 82.5 = par − 0.8 rates − 16.9 credit: the discount is mostly credit …” — worded
   by whichever part dominates).
   Table (credit block FIRST so it is on screen before the table scrolls sideways; size/equity context trails):
   Ticker · Issuer · Official · Implied · Gap · Spread · Δ med · 10y · Δ 10y · Dur · DTS · YTW · Debt $B · Wtd px ·
   Bonds · Mkt cap · 1M · 1Y, sortable, with the issuer's own row tinted (`tr.self`) and the peer median
   — computed EXCLUDING the issuer — as a footer row (`tr.med`). Δ columns are tinted as credit (wider = red).
   Row click → Issuer.
6. Issuer curve chart: scatter of each bond's YTW vs years-to-maturity (corporate, secured bonds hollow
   markers), the government curve of the family's MAIN currency as a line — the currency carrying the most
   USD face across its bonds: USD → Treasury curve, EUR → "Bund curve" (curve.json `curves` DE..Y), GBP → gilts,
   CHF → Swiss Confederation, SEK/NOK/DKK/AUD/CAD likewise, Treasuries as the fallback — and the rating-peer
   median line (calibration median for the issuer's official code per bucket, plotted at bucket midpoints, added
   to that curve; `calibration_eu` when the family is EU or a mixed family whose main currency is not USD, else
   `calibration`). Legend and caption name the curve and the calibration set; the caption notes that bonds in the
   family's other currencies sit on their own curves. Hover shows the bond description, currency and venue.
7. Bonds table (all bonds of the family, from bonds.json, default sort by maturity): Description · Venue ·
   Coupon · Maturity · Yrs · Ccy · Price · 1D% · YTW · g-spread · Dur · Mac · Cvx · DV01 · DTS · Outstanding ($M) · Traded ($M) · S&P ·
   Moody's · Fitch · Implied · flags (distressed, secured), under the bond-table segments (see Layout). Sortable headers; distressed rows get a subtle red
   left bar. The count line adds the currency mix ("31 bonds · $31.3B face · 28 EUR, 2 USD, 1 GBP").

### Ratings
1. Bar chart of monthly downgrades (down bars, red) vs upgrades (up bars, green) for 36 months, with
   to_junk (fallen angels) and to_ig (rising stars) shown as small markers/labels.
2. Filters: window (30d / 90d / 1y / 5y), direction (all/down/up), agency, crossings only (to_junk|to_ig),
   listed only, sector select (sectors present among the joined actions; persisted), search. Table: Date · Issuer
   (sub-issuer + family) · Sector · Mkt cap · From → To · Agency · Notches · Flags · Official now · Implied · Spread ·
   Debt · Stock 1D · 1M · 1Y. Row click → Issuer.

### Universe
Issuer table over issuers.json (corporate by default; toggle to include agency/government families).
Filters: search, sector select (`sector_ck || sector`, grouped cockpit axis / TradingView; persisted), rating
bucket (IG / HY / NR / BBB-only / split), market chips "All markets ·
US · Europe" (Europe = `mkt` "EU" or "US+EU", US = anything but EU-only), listed only, min debt ($B),
"distressed only", "market harsher by ≥ N notches". Sortable columns: Ticker · Issuer · Sector · Mkt cap · Stock · Mkt (plain
US / EU / US+EU, the currency list as a tiny muted suffix for non-USD-only families and in the cell hover) ·
S&P · Moody's · Fitch · Implied · Gap · Spread · 10y · Dur · DTS · DV01 $/bp (dts_w, dv01_usd; hover
definitions from FAM_TIP) · Wtd px · Min px · YTW · Debt · Bonds · 1D bond
(cell hover says "outstanding-weighted" when `chg_w === "outstanding"`) · Distressed $ · Last S&P action (date +
move) · then the stock return ladder 1D · 1W · 1M · 3M · 6M · YTD · 1Y (`RET_COLS`) as the last segment. Count line adds "· N with European listings". Render 150 rows at a time with "show more". Row click → Issuer.

### Bonds
Bond-level screener over bonds.json (lazy). Filters: issuer/description search, sector select (the family's
`sector_ck || sector` via issuers.json; persisted), kind (corporate|government),
market chips "All markets · US · Europe" (bond `mkt`), rating bucket, maturity range (years), min spread, max
price, distressed only, min traded today, exclude secured. Sort by any column; show 300 at a time. Columns:
Bond (link to the bond's own TradingView page, `sym` with ":" → "-", ISIN in the hover) · Family · Sector · Mkt cap
(the family's, looked up by `fam`) · Venue (compact
code, exchange name on hover) · Coupon · Maturity · Yrs · Ccy (USD dimmed) · Price · 1D% · YTW · g-spread ·
Dur · Mac · Cvx · DV01 · DTS (≈ on Dur = rebuilt duration) · Outstanding ($M USD; native face `out_ccy` + currency and the FX rate on hover) · Traded ("—" with the
hover "exchange quote, no traded volume" for European bonds without a volume) · S&P · Moody's · Fitch · Implied.
Count line reads "20,823 US + 4,280 European bonds · of 28,305". Click → Issuer.

### Curve
1. Treasury curve chart (tenor on x, yield on y) + table with 1D change in bp.
2. "Government curves by currency": compact table US (reference) / DE / GB / CH / SE / NO / DK / AU / CA ×
   2Y · 5Y · 10Y · 30Y from curve.json `curves` ("—" where a market has no such benchmark), then an FX line
   "FX at build, USD per unit: EUR 1.143 · GBP 1.331 · CHF 1.217 · SEK 0.1015 …" from `fx`. Beside it the ETF
   strip: LQD, HYG, JNK, TLT, MOVE — close, 1D, 1W, 1M, YTD, 1Y.
3. Calibration table: rows = rating notch (AAA … CCC), columns = maturity buckets, cell = median g-spread
   (bp) with n in small text; a light sequential tint by value. Title "What each rating trades at today" with a
   "US / Europe" chip toggle switching between `calibration` and `calibration_eu` (note and header tips follow).

### About
Opens with two guides from web/guide.js: **Reading a bond rating** (`#tab=about&sec=guide`) then **Reading
an issuer page** (`#tab=about&sec=issuerguide`, `issuerGuideHTML()` — what each issuer panel is for, spread vs
price, the peer cuts and the two Δ columns, curve shape, an eight-question checklist, print-recency caveats;
both linked from the Issuer ratings panel header).
The rating guide (linked from the
Issuer page's Ratings panel): the three agency ladders with plain-English meaning and long-run default rates,
the short-term scale, label conventions (modifiers, outlook vs watch, notching, split ratings), the BB-vs-B
expected-loss worked example with today's median spread per junk notch from curve.json, and how the
dashboard's codes / official / implied / gap / distress map onto the ladder.
Then sources (from meta.sources), delays, one paragraph "European listings" (venues, last finished session's
exchange prices without volume, name-based join to the cockpit's European universe and the family keys, covered bonds
as secured, spreads over each currency's own government curve, USD conversion for $ columns), definitions:
g-spread, z-spread, YTW, distressed (≥1,000 bp or ≥10% YTW),
market-implied rating (bucket-matched median spread, outstanding-weighted), rating code scale, family vs
sub-issuer (FINRA prefix), secured/EETC paper, caveats (Moody's/Fitch histories absent on the anonymous feed;
stale prints; issue-level vs issuer ratings; negative spreads = tender/M&A situations).

## Style
Tokens (light): --bg:#f6f8fa --panel:#fff --panel2:#eef1f5 --line:#dde2ea --text:#0f141b --muted:#57626f
--dim:#8a94a1 --accent:#2962ff --green:#12916a --amber:#b3730a --red:#cf2f38 --blue:#1f7ed0 --violet:#6d4fe0
--hover:#f1f5fa --rowline:#eef1f6; dark: --bg:#0a0c10 --panel:#12161c --panel2:#171c24 --line:#232b36
--text:#e7eef7 --muted:#98a4b3 --accent:#3b82f6 --green:#38c793 --amber:#f0a832 --red:#e5484d.
Fonts: system sans for text, ui-monospace for numbers (right-aligned). Body 13px. Sticky table headers,
horizontal scroll inside `.wrap`, never the page. Compact: the Home page should show the verdict, KPIs and the
first board above the fold on a 1440×900 screen.

## Layout
Screener tables (`.wrap[data-tbl]`: universe, bonds, ratings, issuer bonds) are sized by `fitWraps()` to fill the
viewport below their top edge, leaving room for the show-more button and the one-line footer, and re-fitted on
every DOM change and resize. Home boards keep a fixed 430px cap so several boards stay visible. Every `tableHTML`
table ends in an empty filler column (`th.fill`/`td.fill`, width 99%) that takes the spare width on wide screens, so
the Issuer / Bond description column (flag `g`) stays capped at its text (`.nm` 30ch, `.nm.w` 44ch, full name on
hover) and the numeric columns stay packed next to it — no empty band inside the table. Wider than the wrap
(the Home boards at 1440px, ~1,510px of columns) the table scrolls horizontally inside the wrap.

Column segments (`gate` / `gateLabel` / optional `gateTip` on the first column of a block; app.js `tableHTML`): a
coloured left rule down the table and a small uppercase tag above the header — borders, never fills. Family-level
tables (Universe, Home boards, Ratings, Peers) run ISSUER · RATING · SPREAD · SIZE · STOCK — the stock return
ladder is the LAST segment everywhere (2026-09-23), so credit is on screen before the table scrolls sideways. Bond
tables (Bonds tab, Issuer › Bonds) run BOND (description, family, sector, mkt cap, venue) · TERMS (coupon, maturity,
yrs, ccy) · PRICE (price, 1D%, YTW, g-spread) · RISK (dur, mac, cvx, DV01, DTS) · SIZE (outstanding, traded) ·
RATING (S&P, Moody's, Fitch, implied); each tag carries a one-line definition on hover. Hues: id grey, eq teal,
rate red, spr blue, size violet, val/term amber, qual/risk olive (`--gate-*` tokens, styles.css).

## Hover definitions
Every metric carries a one-line definition as a native `title` tooltip: table headers (looked up by header text
then column key in app.js `TIP_H` / `TIP_K`; the shared Sector / Mkt cap pair carries its own `SEC_TIP` /
`MCAP_TIP`), the sector selects (`SEL_TIP`), KPI tiles (`KPI_TIP`), the Issuer stock strip (`STRIP_TIP`),
ETF cards (`ETF_TIP`), the ratings boxes (`AG_TIP`), and the Curve tenor/calibration headers.

## Formatting
bp 0dp; % 1dp (2dp for yields); $ face as $B 1dp (≥1B) else $M 0dp; prices 2dp; dates ISO; null → "—".
Signed numbers: green/red text only. Never colour whole cells except the calibration tint.
