# Coverage gap: why so many Markets-tab names show empty bond data

Analysis-only pass, 2026-09-23. Question: why do many cockpit companies show no bond row, and how
much of that is fixable? Sources: `issuers.json`/`bonds.json`/`by_symbol.json` (this repo),
`rotation.json` (cockpit universe, 16,429 rows / 22 markets), and two fresh TradingView bond-scanner
pulls (full 169,010-bond universe, paged `[0,80000]`+`[80000,169010]`, columns exchange/country/
currency/issuer/outstanding/typespecs/isin/maturity/rating). No other data source used; nothing in
the pipeline was changed.

**Headline: coverage is overwhelmingly a market-cap story, not a bug — bonds are a large-cap
phenomenon and most cockpit names are simply too small to have public debt. But a real, fixable
slice exists: roughly $1.6 trillion of already-identified US corporate debt sits unjoined to a
cockpit ticker purely from a join-logic gap, and a similar-sized slice of European debt is one
venue-list edit away.**

## 1. Cockpit-side coverage by market

Coverage tracks market cap tightly: median cap of covered names is 5-50x the median of uncovered
names in every market. The count of large ($10B+) caps with *no* bond row is the suspicious part.

| Market | Names | With bond | Cov% | Med cap w/ ($B) | Med cap w/o ($B) | $10B+ blanks |
|---|---:|---:|---:|---:|---:|---:|
| United States | 3,641 | 1,137 | 31.2 | 11.9 | 1.7 | 332 |
| China | 5,035 | 3 | 0.1 | 136.4 | 1.0 | 292 |
| Japan | 1,458 | 29 | 2.0 | 33.5 | 1.1 | 122 |
| India | 1,084 | 14 | 1.3 | 20.0 | 1.3 | 112 |
| Hong Kong | 983 | 22 | 2.2 | 6.3 | 1.9 | 176 |
| Canada | 510 | 29 | 5.7 | 12.5 | 1.4 | 75 |
| Taiwan | 774 | 2 | 0.3 | 29.9 | 0.8 | 63 |
| Korea | 571 | 12 | 2.1 | 19.6 | 0.9 | 47 |
| Australia | 349 | 7 | 2.0 | 24.9 | 1.2 | 29 |
| Sweden | 230 | 32 | 13.9 | 12.4 | 1.1 | 12 |
| Switzerland | 158 | 74 | 46.8 | 5.1 | 1.6 | 12 |
| Germany | 209 | 75 | 35.9 | 10.2 | 1.5 | 12 |
| Singapore | 200 | 3 | 1.5 | 54.4 | 0.7 | 11 |
| Spain | 102 | 19 | 18.6 | 13.5 | 1.7 | 11 |
| Italy | 132 | 14 | 10.6 | 20.9 | 1.5 | 16 |
| Netherlands | 63 | 13 | 20.6 | 13.7 | 4.6 | 16 |
| France | 218 | 89 | 40.8 | 7.9 | 1.0 | 7 |
| Poland | 89 | 6 | 6.7 | 12.2 | 1.0 | 7 |
| Norway | 114 | 28 | 24.6 | 1.7 | 1.2 | 5 |
| Finland | 69 | 25 | 36.2 | 2.5 | 0.8 | 5 |
| UK | 381 | 94 | 24.7 | 9.9 | 0.9 | 9 |
| Denmark | 59 | 16 | 27.1 | 11.9 | 1.7 | 3 |
| **Total** | **16,429** | **1,743** | **10.6** | — | — | **1,374** |

US/UK/France/Germany/Switzerland/Nordics coverage (25-47%) is respectable given only $50M+ names
count at all; China/Japan/India/Taiwan/Korea/Hong Kong/Singapore/Australia/Canada (0.1-5.7%) are the
real gap — measures 2-4 explain why. **Caveat:** a real but modest share of the "$10B+ blank" count
is a labeling artifact, not a true gap — cross-listings and share classes where one line is covered
and its twin isn't (e.g. GOOG is joined, GOOGL isn't; BRK-A is joined, BRK-B isn't; TSM's US ADR and
its Taiwan primary listing 2330.TW are both blank because neither carries the debt). A spot-check
found 35 of the 332 US blanks (10.5%) name-collide with an already-covered listing in another market.

## 2. Join gap: families we already hold but never matched to a ticker

`issuers.json` has 3,546 bond families; **1,754 (49%) carry no `ck`** — all of them FINRA/US-sourced
(European families always get a `ck` by construction of the name-join). 1,723 are corporate
(**$3,486B** outstanding), 31 are government/agency (**$514B** — Federal Farm Credit, FHLB, Fannie,
Freddie, TVA: no listed equity exists, not fixable by any join, not a gap).

**Top of the no-`ck` corporate list** (40 largest by outstanding):

| Family | Issuer | Out ($B) | Family | Issuer | Out ($B) |
|---|---|---:|---|---|---:|
| PEMX | Petróleos Mexicanos | 47.8 | ANZ | ANZ Banking Group | 22.6 |
| PCG/ELECTRIC | Pacific Gas & Electric | 44.0 | CDEL | Codelco | 22.5 |
| HYMLF | Hyundai Capital America | 40.1 | ATHU | Athene Global Funding | 21.4 |
| BP | BP Capital Markets America | 38.3 | CHGCY | Roche Holdings | 20.9 |
| EDP | Enterprise Products Op. | 32.8 | BAMX | BMW US Capital | 20.9 |
| TWIX | Mars, Inc. | 31.5 | BAYZ | Bayer US Finance | 20.7 |
| NTXFF | BPCE SA | 28.9 | ECIF | Électricité de France | 20.6 |
| SDBO | Saudi Arabian Oil (Aramco) | 28.0 | BRK/PACIFICO | PacifiCorp | 19.9 |
| BEIG | Beignet Investor LLC | 27.3 | TOT | (ETF, not an issuer) | 19.8 |
| BTI/X | B.A.T Capital Corp. | 27.1 | TVC | Tennessee Valley Authority | 19.5 |
| NEE/FLORIDA | Florida Power & Light | 27.0 | NSRG | Nestlé Holdings | 19.4 |
| SO/GEORGIA | Georgia Power | 26.0 | RABO | Rabobank (NY branch) | 19.1 |
| RDS | Shell Finance US | 26.0 | TRP | TC Energy (TransCanada) | 19.0 |
| ETE | Energy Transfer LP | 25.6 | NRX | Nat'l Rural Utilities Coop | 18.7 |
| SRE/DELIVERY | Oncor Electric Delivery | 25.6 | XEL/COLORADO | Public Service Co. Colorado | 17.6 |
| D/VIRGINIA | Virginia Electric & Power | 24.7 | GLCNF | Glencore Funding | 17.4 |
| CHTR/CCO | CCO Holdings | 24.1 | VLKAF | Volkswagen Grp America Fin. | 17.1 |
| BRK | Burlington Northern Santa Fe | 22.9 | *(+14 more, $9-17B each: GSK, EXC/CONSTELL, AEP/TEXAS, GE/HUGHES, TSM, CMS/CONSUMER, XEL/MINNESOT, EXC/BALTIMOR, BXP, AEE/ELECTRIC, PNW/SERVICE, WEC/WISCONSI, CHTR/WARNER, FMCC/FEDERAL)* | | |

**Root cause, traced in code:** `split_families()` puts an issuer under its FINRA ticker root only
if the issuer's name textually relates to that root's stock description; wholly-owned opcos with a
different legal name (Pacific Gas & Electric Co. vs. "PG&E Corporation", Florida Power & Light vs.
"NextEra Energy") get split into a `ROOT/WORD` sub-family — correctly, since the root is sometimes
reused by an *unrelated* issuer (documented in DATA_NOTES: CG, GE). Split-offs only get a `ck` if
`stock_map.py`'s page-scrape happens to resolve their own primary symbol, which it rarely does for
subsidiaries with no separate listing. **All of the families above have `stock: null`** — the
page-scrape path was never going to find them.

**Two independent recovery signals, both computed from data already on hand:**

- **Root-ticker match** — family's FINRA root equals a cockpit US ticker: **266 families, $808.9B**.
- **Name-token match** (same token logic `eu_bonds.py` already uses for Europe, run against *all*
  22 markets, not just the 12 European ones): **336 families, $984.3B** matched.
- **Union of either signal: 566 families, $1,605.4B** — 46% of all unjoined US corporate debt,
  recoverable with zero new data. **Both signals agree: 36 families, $187.7B** — safe to auto-apply.
  **33 families disagree** and need a human pick; spot-checking the largest ones shows the two
  signals make *different* mistakes, so neither alone is trustworthy:
  - Root right, name wrong (generic-word collision): SO/GEORGIA → name-matcher wrongly proposed
    "Georgia Capital Plc" (the country, not the US state); XEL/COLORADO → wrongly proposed a Hong
    Kong "Public Financial Holdings"; BCE → wrongly proposed "AJ Bell Plc" (shared word "Bell").
  - Name right, root wrong (the exact reused-ticker trap DATA_NOTES already warns about): **SI**
    (Siemens Financieringsmaatschappij, $14.3B) — ticker SI is now Shoulder Innovations, an unrelated
    small-cap; name-match correctly finds SIE.DE. **GE/HUGHES** (Baker Hughes, $12.2B) — root GE is
    now GE Aerospace; name-match correctly finds BKR. **SAIC/LEIDOS** ($5.5B, pre-spinoff debt) —
    name-match correctly finds LDOS, not today's SAIC. **EXC/CONSTELL** ($12.9B) — Constellation
    Energy was spun out of Exelon in 2022; name-match correctly finds CEG.

  Net: agreement is the safe-auto-apply set; disagreement is a **~33-name** manual queue, not a
  blind rule either way.

## 3. Venue gap: bonds on exchanges we don't pull

Full universe pulled fresh (169,010 bonds, 2 requests). After dropping ISINs already held, keeping
corporate typespecs, converting every currency to USD at the cockpit's own FX table, and keeping
≥$50M: **46,302 incremental bonds**, of which **3,263 sit on a venue we don't currently pull.**

| Venue not pulled | Bonds | Issuers | Outstanding | Mostly |
|---|---:|---:|---:|---|
| HAN | 1,479 | 457 | $1,159.9B | Germany 434, US 230, France 202, Netherlands 115 |
| OTCB | 427 | 9 | $485.0B | Denmark 339, Finland 84 (a few huge sovereign/agency prints) |
| EUROTLX | 567 | 132 | $452.8B | Italy 395, Germany 39, France 36 |
| LSX | 132 | 49 | $108.2B | Germany 70, Switzerland 18, Austria 12 |
| NASDAQDUBAI | 114 | 32 | $105.5B | Indonesia 42, UAE 41, Saudi Arabia 12 |
| BX | 72 | 41 | $69.1B | Germany 17, Netherlands 14, US 10 |
| HKEX | 102 | 79 | $56.3B | China 83, Hong Kong 14 |
| LS | 76 | 33 | $51.3B | Germany 50, Austria 9, Switzerland 8 |
| ASX / GPW / CHIXAU / SZSE / SSE / TSX / others (11 more) | ~294 | ~180 | ~$120B | Australia, Poland, China, Canada |

**Biggest single finding: HAN, OTCB, EUROTLX, LSX, BX and LS are the same kind of German/Nordic/
Italian retail bond venue we already pull (FWB/SWB/DUS/MUN/GETTEX/TRADEGATE/HAM/SIX).** 950 of HAN's
1,479 bonds, 424 of OTCB's 427, and 502 of EUROTLX's 567 are issuers **already domiciled in one of
our 12 European markets** — i.e. `eu_bonds.py`'s existing name-matcher would pick most of them up
unchanged. Combined across these six venues, **$1,607B** of incremental bonds belong to issuers in
markets we already model. This is a venue-list edit, not new logic.

**Thin-market name-join estimate** (Japan/China/Hong Kong/Australia/Canada/Korea/India/Singapore/
Taiwan issuers among the same incremental bonds, matched only against that market's own cockpit
names, same token logic):

| Market | Incr. issuers | Outstanding | Matched | Matched $ |
|---|---:|---:|---:|---:|
| China | 156 | $72.2B | 79 | $32.6B |
| Australia | 21 | $67.1B | 16 | $46.1B |
| Canada | 22 | $32.7B | 14 | $26.5B |
| Japan | 13 | $29.2B | 10 | $25.2B |
| India | 3 | $13.6B | 0 | $0.0B |
| Korea | 1 | $11.3B | 0 | $0.0B |
| Hong Kong | 12 | $9.5B | 3 | $3.6B |
| Singapore | 2 | $2.1B | 1 | $1.4B |
| **Total** | **230** | **$237.7B** | **123** | **$135.4B** |

Top candidate pairs (by outstanding): Commonwealth Bank of Australia → CBA.AX ($14.7B), National
Australia Bank → NAB.AX ($14.6B), Royal Bank of Canada → RY.TO ($7.7B), Bank of Montreal → BMO.TO
($6.9B), ICBC (3 related sub-issuer names) → 601398.SS (~$11.5B combined), Macquarie Group →
MQG.AX ($6.1B), NTT Finance → 9432.T ($5.4B), SoftBank Group → 9984.T ($4.4B), National Bank of
Canada → NA.TO ($4.3B), BHP Billiton Finance → BHP.AX ($4.2B), TD Bank → TD.TO ($4.0B), Mizuho
Financial Group → 8411.T ($3.7B), Toyota Motor Finance (Netherlands) → 7203.T ($3.2B), East Japan
Railway → 9020.T ($2.4B), Bank of Nova Scotia → BNS.TO ($2.3B), Sumitomo Mitsui Financial Group →
8316.T ($2.0B), China Taiping Insurance → 0966.HK ($2.0B), DBS Bank (London Branch) → D05.SI ($1.4B),
Muyuan Foods → 002714.SZ ($1.4B), Macquarie Bank → MQG.AX ($1.4B), Bank of East Asia → 0023.HK
($1.3B), New Hope Liuhe → 000876.SZ ($1.2B), Wen's Foodstuff Group → 300498.SZ ($1.2B).

Largest **unmatched** (genuinely need a broader net, not just this pass), traced to two distinct,
fixable tokenizer gaps: Government of India ($12.7B) and Republic of Korea ($11.3B) are sovereigns
with no equity, out of scope. **Westpac Banking Corp. ($10.1B)** misses only because the shared
matcher's legal-suffix list drops abbreviated "Corp." but not spelled-out "Corporation" — the
cockpit's own name is "Westpac Banking **Corporation**", so the two token sets disagree by one word
and the match is rejected; adding "corporation" next to "corp" in the stopword list fixes this and
everything like it. **ANZ Banking Group ($8.5B)** misses because the cockpit's TradingView name
("ANZ Group Holdings Limited") reduces to the single token "anz", while the bond issuer spells out
"Australia & New Zealand Banking Group" — no shared token exists, so no generic tokenizer fix
reaches it; it needs one alias-dict entry, the same mechanism already used for BMW/e.on/VW. Two
smaller misses for context: Tencent Holdings ($2.5B) is China-domiciled but Hong Kong-listed, so a
same-country-only pass misses it (would need a China ↔ Hong Kong cross-check); American Honda
Finance ($2.2B) leads with a regional prefix ("American") the matcher isn't built to strip.

## 4. Structural gap: markets absent from TradingView entirely

Currency counts across the full 169,010-bond universe confirm which domestic corporate bond markets
TradingView simply doesn't carry, independent of any venue we choose to pull:

| Currency | All bonds (of 169,010) | Corporate | Corp outstanding | Reality |
|---|---:|---:|---:|---|
| EUR | 81,009 | — | — | (covered) |
| USD | 69,568 | — | — | (covered) |
| JPY | 33 | 5 | $2.8B | Essentially absent — Japan's huge domestic corporate bond market isn't here |
| CNY (onshore) | 241 | 122 | $20.3B | SZSE/SSE only, a rounding error against China's real onshore market |
| KRW | 11 | 1 | ~$11B | Essentially absent |
| INR | 120 | 1 | ~$13B | Almost entirely government paper; the 1 corporate row is unusable |
| TWD | 21 | 15 | **null** | The 15 TWSE rows exist but carry no `outstanding_amount` at all — unusable even if pulled |
| SGD | 101 | 7 | $2.8B | Thin |
| HKD | 27 | ~10 | small | Hong Kong corporates overwhelmingly fund in USD, not HKD |
| AUD | 1,570 | 678 | $266.7B | But 96% of this is Eurobond-style AUD paper cross-listed on **German** retail venues, not ASX-domestic |
| CAD | 1,252 | 381 | $483.9B | Same pattern — mostly German-venue-quoted, not TSX-domestic (true TSX corporate-bond coverage is ~$2B/23 bonds, see §3) |

**Plain statement: domestic-currency corporate bonds for Japan, China (onshore), Korea, India,
Taiwan and Hong Kong are structurally absent from TradingView's bond scanner** — this isn't a venue
we forgot to pull, it's a market TradingView doesn't carry at exchange level. Australia and Canada
*look* better only because of Eurobond paper aimed at European retail investors; the real ASX/TSX
domestic corporate bond market is just as thin as the others. No amount of additional TradingView
pulling closes this; it would need a different data source per country, which conflicts with the
current TradingView-only sourcing rule.

## Ranked fixes (impact per unit of effort)

| # | Fix | Effort | Recovers |
|---|---|---|---|
| 1 | **Widen the European venue pull**: add HAN, OTCB, EUROTLX (and LSX/BX/LS as a stretch) to the existing European-venue list; matcher and $50M/corporate filters already handle it unchanged | Trivial — a venue-list edit, no new logic | ~$1.6T of incremental bonds, issuers already in our 12 EU markets |
| 2 | **Auto-join US root/subsidiary split families**: when a `ROOT/WORD` family's root is itself a cockpit US ticker *and* the independent name-token match agrees, assign `ck` automatically; where the two signals disagree, route to a short manual list | Small, targeted code change + a one-time ~33-name manual review | $187.7B auto (36 families) immediately; up to $1.6T total (566 families) after the manual pass |
| 3 | **Extend the name-join to non-EU markets** (Japan/China/Hong Kong/Australia/Canada/Korea/India/Singapore/Taiwan), reusing the same token-matching code path against each market's own cockpit names | Moderate — one new matcher instance, no new data needed for the first pass | $135.4B / 123 issuers from data already pulled; more with a dedicated HKEX/ASX/TSX pull, which is still thin on-exchange |
| 4 | **Accept the structural ceiling**: JPY/CNY-onshore/KRW/INR/TWD/HKD domestic paper, and true ASX/TSX-domestic AUD/CAD paper, are not obtainable from TradingView at all | N/A — policy decision, not an engineering fix | Nothing further from this source; flags where a dedicated local-market feed would be needed if ever in scope |
| — | *(Housekeeping, not a pipeline fix)* ~10% of ">$10B blank" names are cross-listing/share-class twins of an already-covered name (GOOG/GOOGL, BRK-A/BRK-B, ADR vs. primary listing) | Trivial, cosmetic | Clarifies the Markets-tab display, not bond coverage |

## Applied 2026-09-23 — fix 1 measured

HAN, OTCB, EUROTLX, LSX, BX and LS were added to `eu_bonds.EU_VENUES` (ranked last in `VENUE_PREF`) and the
pipeline re-run live the same day. Result: European bonds 4,280 → 4,394 (+114), companies 465 → 466, 207
bonds now take their quote from a new venue (EUROTLX 106, OTCB 95, BX 6). The projected ~$1.6T did not
materialise because the projection counted issuers *domiciled* in the 12 European markets, while the pipeline
keeps only bonds whose issuer name-matches a listed cockpit company: of 17,931 distinct ISINs across the 18
venues, 4,394 match. The remainder is unlisted paper (agencies, Landesbanken, covered-bond and funding
vehicles) plus an unmeasured share of matcher misses — the fetcher discards unmatched rows, so splitting the
two needs a debug dump of the unmatched issuers (not built). Fixes 2 and 3 remain the real recoverable slice.

## Applied 2026-09-23 — fixes 2 and 3 measured

Live re-run the same evening (`./run_all.sh --no-history`, 65 s). Existing joins: all 1,793 kept their `ck` (two families
changed KEY, not ck — ENR/PERSONAL and SMFG/EAST → SMFG/ASIA — because the `ROOT/WORD` tie-break is now deterministic;
it used to depend on Python's set order, which made override keys unreliable). Totals: families with a cockpit symbol
1,793 → **2,102**, cockpit names with a bond row (by_symbol.json) 1,743 → **1,924**, European-venue bonds 4,394 → 5,271,
families 3,547 → 3,651, FINRA+venue merged families 38 → 81.

**The plain European matcher is NOT safe for FINRA families.** Its first pass on the 21 non-US markets joined Mars →
Mars Group Holdings (a Japanese pachinko operator), Discovery → SK Discovery, Continental Resources → Continental AG,
Nippon Life → Nippon Gas, Sumitomo Life → Sumitomo Corp, Georgia-Pacific → Georgia Capital, Pfizer Inc → Pfizer India,
KBC Bank → a Chinese "KBC Corp", Hyundai Capital → HD Hyundai. FINRA issuers are global, so one shared word is not a
company. `eu_bonds.match_strict` adds, on top of the token rules: every issuer word beyond the company's must be
finance-vehicle / branch / geography / numeral boilerplate (`BOILER`), a one-word company name only matches an issuer
of its own country (China and Hong Kong pooled), a one-word name that starts 3+ companies of its market (Mitsubishi,
Sumitomo, Hanwha) only takes an issuer with no extra word at all, two companies that reduce to the same tokens
(SoftBank Group / SoftBank Corp) are ambiguous, all-generic names need the same country, and the two-letter group
tokens HD/SK/LG/GE/TV/HC/GS/JD are kept. A 12-entry raw-prefix alias table (`NAME_ALIAS`) covers what no rule reaches
(ANZ, BMW, BHP Billiton, SoftBank ×2, SHK Properties, CLP Power, APA Infrastructure, Xiaomi Best Time, Glencore,
Experian, Goodman US Finance). Every rejected candidate is written to the review list with its reason.

| Fix | Joined | Outstanding | Five largest |
|---|---:|---:|---|
| 2 — US root + name agree | 5 families | $59.3B | BP → BP $38.3B · SLB $7.6B · AVB $6.9B · IBM/IBM → IBM $4.9B · LEG $1.5B |
| 3(i) — FINRA families by name + country, 21 non-US markets | 78 families | $374.2B | RDS → SHEL.L $26.0B · ANZ → ANZ.AX $22.6B · CHGCY → RO.SW $20.9B · BAMX → BMW.DE $20.9B · BAYZ → BAYN.DE $20.7B |
| &nbsp;&nbsp; of which the nine non-European markets | 44 | $139.3B | ANZ, NTT → 9432.T $15.7B, MQBK → MQG.AX $13.2B, BBL → BHP.AX $13.8B, CMTD → 8309.T $11.5B |
| &nbsp;&nbsp; of which European markets (never name-joined before) | 34 | $234.9B | Shell, Roche, BMW, Bayer, Volkswagen, Mercedes-Benz, Glencore, Enel, Anglo American, Telefónica |
| 3(ii) — European-venue bonds of the nine markets' issuers | 95 new families (498 bonds) + 42 existing FINRA families merged | $386.8B new / $643.6B in 804 bonds across 137 families | TD.TO $45.8B · CM.TO $37.6B · BNS.TO $30.4B · BMO.TO $26.7B · 8411.T Mizuho $26.3B (RY.TO $51.5B merged into the FINRA RBC family) |
| Overrides (data/family_overrides.json, 130 entries) | 125 joins, 5 blocks | $844.4B | PCG/ELECTRIC → PCG $44.0B · EDP → EPD $32.8B · BTI/X → BTI $27.1B · NEE/FLORIDA → NEE $27.0B · SO/GEORGIA → SO $26.0B |

3(ii) by market: Australia 27, Hong Kong 17, Canada 16, Japan 13, China 9, India 6, Singapore 3, Taiwan 2, Korea 2.
The estimate of 36 auto-joins for fix 2 was made with the plain matcher; under the strict one only 5 agree and the
opcos with a different legal name (Pacific Gas & Electric, Florida Power & Light, Georgia Power, Oncor, ComEd, ...)
went through the override file instead — that is the intended design: a root match alone never joins.

**Review list** `data/family_join_review.json`: **352** families (76 of them ≥ $1B) — 145 root-only (the root is a
cockpit US ticker but the name says nothing: TSMC Arizona, Virgin Media Secured Finance, DIRECTV Financing), 138
name-rejected (a candidate the strict rules refused, kept with the reason: Mars, DP World, Ares Strategic Income Fund,
Sinopec Group, Allied Universal, Nippon Life), 45 US-name-only (HUB International → Hub Group is wrong, most others
are right but wait for a second signal), 19 root-vs-rejected-name, 4 root-vs-name, 1 root-vs-foreign-name. Every pair
above $2B in the joined lists was eyeballed; the five blocked by hand are parent-group or grandparent vehicles
(Greenland Global Investment, SK On, CNPC Global Capital, China State Construction Finance (Cayman)).

Not fixed, by design: a FINRA family joins the line the name finds (Shell Finance US → SHEL.L, the UK line, while BP
joins the US ADR line BP through its root) — the cockpit carries both lines and the export is one row per symbol;
Pfizer Inc's EUR bonds on Frankfurt stay unmatched because the venue pass only serves the 21 non-US markets.
