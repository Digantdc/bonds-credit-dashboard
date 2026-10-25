# Bond-coverage research, lane L1 (Americas + Europe + global identifiers)

Run 2026-10-14. Budget used: 46 WebFetch, 10 WebSearch. Method: WebFetch only (no shell), so no HEAD requests: file
sizes are UNKNOWN and no bulk file was downloaded. Rules checked: market data only TradingView/IBKR (every source below
is REFERENCE data, none is used for prices); no usage-billed APIs; no sign-ups.
Tags: VERIFIED = seen on the page/API this run (quote <=15 words); UNVERIFIED = not seen / from search snippet or memory;
CONTRADICTED = the page says otherwise.

## 1. Headline

The single best free official source is the **ESMA FIRDS register** (EU/EEA). It is queryable per issuer LEI over a
public JSON endpoint, needs no key, and it contains 144A and Reg S notes as soon as they trade on any EU/EEA venue
(MTFs, systematic internalisers, Frankfurt/Stuttgart/Munich, Luxembourg, Warsaw Catalyst, Nasdaq Stockholm). It returned
13 ISINs for CoreWeave (today the Cockpit has 2) including the 9.25% 2030 144A senior notes. It is not limited to EU
issuers. Join key is the **issuer LEI**, so GLEIF (CC0, free API, Level 2 parent/child) is the second pillar, because many
bonds sit in finance subsidiaries (Siemens Financieringsmaatschappij, Volvo Treasury AB, Ford Motor Credit, CoreWeave SPVs),
not in the listed parent. FINRA, CIRO, SIX and Oslo Bors reference files are excluded (terms or paid). SEC EDGAR is a
gap-filler for US filers only (no CUSIPs, no clean enumeration).

## 2. Sources ranked by value

| # | Source | Answers | Auth | Reuse terms | Verdict |
|---|--------|---------|------|-------------|---------|
| 1 | ESMA FIRDS Solr register (per-LEI JSON) + FULINS_D/DLTINS bulk | what bonds exist on EU/EEA venues: ISIN, issuer LEI, CFI, coupon, maturity, total issued nominal, ccy, seniority, venue | none | reproduction authorised with source acknowledged (general ESMA notice; FIRDS-specific licence not found) | USE (primary reference) |
| 2 | GLEIF API + Level 2 + ISIN-LEI file | company -> LEI -> subsidiaries/parents; ISIN -> LEI | none (API); bulk files free | CC0 for LEI data (VERIFIED) | USE (join backbone) |
| 3 | SEC EDGAR (data.sec.gov, sec.gov/Archives) | US filers: that a 144A/registered note exists, coupon/maturity/amount/trustee, from 8-K/10-K text | none, declare User-Agent, 10 req/s max | US federal filings; not checked this run | USE as gap-fill/verification only |
| 4 | FCA FIRDS (UK) | UK-venue-only bonds (LSE etc.) not in ESMA | none for file listing; download not tested | UNVERIFIED | LATER (bulk only) |
| 5 | OpenFIGI | ISIN/CUSIP/ticker cross-reference, Bloomberg-style names | none (25 req/min) or free key | terms page not read | OPTIONAL |
| 6 | Exchange-native lists (Nasdaq Nordic, Euronext Oslo, GPW Catalyst, Euronext, Borse Frankfurt, LuxSE) | same bonds as FIRDS, plus venue detail | mixed | mixed | NOT NEEDED if FIRDS used; Oslo bond reference file is a sold product |
| 7 | CIRO (Canada) / SEDAR+ | CIRO = trade prices by CUSIP/ISIN; SEDAR+ = filings | none | not checked | EXCLUDE for reference (prices only / no debt list) |
| 8 | SIX Swiss Exchange | Swiss-listed CHF bonds | reference data is a commercial product | commercial | EXCLUDE (CH-only CHF bonds remain a gap) |
| 9 | FINRA (bond search, api.finra.org, TRACE masters) | US TRACE-eligible incl. 144A | OAuth credentials; org credential paid; bond search forbids bots | non-commercial only | EXCLUDE |
| 10 | ANNA / DSB | derivatives ISINs only; ISIN database is a commercial service | registration | n/a | EXCLUDE |

## 3. Source sections

### 3.1 ESMA FIRDS (rank 1)
- URLs. Register search core (per-instrument records, JSON):
  `https://registers.esma.europa.eu/solr/esma_registers_firds/select?q=...&wt=json&rows=N`.
  File index core: `https://registers.esma.europa.eu/solr/esma_registers_firds_files/select?q=file_name:FULINS*&wt=json`.
  Download links come from the index, pattern `https://firds.esma.europa.eu/firds/FULINS_D_YYYYMMDD_01of04.zip`.
- Coverage: instruments admitted to / traded on EU/EEA trading venues and reported by SIs. Not "listed only": 144A and Reg S
  are included because MarketAxess NL (MANL), Tradeweb (TWEM), Bloomberg (BTFE), Stuttgart (STUB), Munich (MUNB), Frankfurt
  (FRAB/FRAV) etc. report them. CoreWeave rows are tagged by the venue names "(144a)" and "(URegS)". Does not include bonds
  that never touch an EU/EEA venue (US-only 144A, SIX-only CHF, TSX-only CAD, Asian domestic).
- Fields seen (VERIFIED on live rows): isin, lei (issuer), gnr_full_name, gnr_short_name, gnr_cfi_code, gnr_notional_curr_code,
  bnd_maturity_date, bnd_fixed_rate, bnd_nmnl_value_total (total issued nominal), bnd_nmnl_value_unit,
  bnd_nmnl_value_curr_code, bnd_seniority (e.g. SNDB), mic, mrkt_trdng_start_date, mrkt_trdng_trmination_date, status
  (UNCH/TERM/NEWS/MODF), publication_date. One row = ISIN x venue (MIC); same ISIN repeats 5-15 times.
- Access: bulk = FULINS_<C|D|E|F|H|I...> weekly full files (FULINS_D = debt, 4 zip parts on 2026-10-10, a Saturday) and DLTINS
  daily deltas (4 parts on 2026-10-13). Sizes UNKNOWN (no HEAD). The register's index shows 12,780 FULINS entries
  and no size field. Per-LEI JSON queries need no bulk download.
- Auth: none. Rate limit: none stated. Observed: group=true, facet.field and leading-wildcard queries over large sets returned
  HTTP 504 (3 of 3 facet/group attempts); simple `lei:X AND gnr_cfi_code:D*` queries with rows<=100 always worked.
  Plan <=1 req/s, rows<=100 and paging with `start=`.
- Query caveat: a `bnd_maturity_date:[2026-10-14T00:00:00Z TO *]` clause was accepted but old maturities (2018-2025) still came
  back, so filter outstanding bonds client-side. Retest with a URL-encoded curl before relying on it.
- Update frequency: register `lastModification` 2026-10-13T07:40:56Z (daily). Record publication dates 2026-10-10/11.
- Licence: VERIFIED on https://www.esma.europa.eu/legal-notice: reproduction "authorised" if "the source is acknowledged".
  No FIRDS-specific licence found: attribute "Source: ESMA FIRDS" on the page and keep the transformation notice.
- Data caveats: nominal totals are issue size at admission, not outstanding after buybacks/amortisation; some rows carry 0;
  floating-rate notes have no bnd_fixed_rate; HSBC Holdings alone has 32,531 "D*" rows because structured notes and
  certificates are CFI D too, so filter on CFI second letter (DB bond, DC convertible, DT/DY notes; drop structured DS/DE)
  and on LEI, never on name (name search found third-party certificates "COREWEAVE INC. Discount" and SEK notes "VOLVO CARS").
- Price content: none (reference only; MIC list shows where it trades).
- Join key: issuer LEI (`lei:`) -> company via GLEIF. FIRDS equity rows also give ISIN -> LEI directly
  (DE0007236101 -> W38RGI023J3WT1HWRP32, VERIFIED), useful for any equity that trades in the EU.

### 3.2 GLEIF (rank 2)
- API base `https://api.gleif.org/api/v1/` (VERIFIED working, no key): `lei-records?filter[fulltext]=...&page[size]=5`,
  `lei-records/{LEI}/direct-children` (Siemens AG returned 459 children in 10 pages of 50), parent endpoints (not called).
- Level 2 caveat: parent/child exists only where the entity reported it; not every finance subsidiary has a parent link
  (UNVERIFIED for Siemens Financieringsmaatschappij: not seen in the first 37 children of page 1).
- Name search is weak: "CoreWeave" gave 5 hits, the operating company is 984500511DP2B6186053; "Ford Motor Company" gave
  Ford Motor Company LEI 20S05OYHG0MQM4VUIC57 plus 9 other entities; so resolve LEIs by ISIN where possible.
- ISIN-to-LEI file: page https://www.gleif.org/en/lei-data/lei-mapping/download-isin-to-lei-relationship-files lists one
  ZIP per day ("isin-lei-YYYYMMDDTHHMMSS.zip", ~07:15 UTC), URL pattern `https://mapping.gleif.org/api/v2/isin-lei/{UUID}/download`
  (UUID per file, so scrape the listing page). Size not stated. Coverage statement on the page: newly issued ISINs from
  "early mover" numbering agencies, legacy ISINs a later plan: so completeness UNVERIFIED (lane L4 is probing this: see gleif_probe.md).
- Licence: VERIFIED https://www.gleif.org/en/meta/lei-data-terms-of-use: "The data available through the Access Service are provided under the CC0 licence".
  No attribution requirement stated; do not imply GLEIF endorsement or use their logo without contacting them.
- Rate limit: none stated on the terms page; ~60 req/min is commonly quoted but UNVERIFIED. 8 calls at <=1/s gave no 429.
- Bulk alternative (UNVERIFIED, not fetched): LEI Level 1 golden copy and Level 2 relationship (RR) CSV/XML daily files on
  gleif.org "Download the Golden Copy" pages; they would let the whole parent->child graph be built offline.

### 3.3 SEC EDGAR (rank 3, US gap-fill)
- Works from this environment: `https://data.sec.gov/submissions/CIK0001769628.json` returned CoreWeave's filing list.
  APIs: submissions, companyfacts, companyconcept, frames; bulk companyfacts.zip and submission.zip rebuilt nightly ~03:00 ET (size unknown).
- Rate/UA: VERIFIED https://www.sec.gov/about/webmaster-frequently-asked-questions: "our current maximum access rate is 10 requests per second"; declare a User-Agent with contact.
- Can we enumerate a company's notes? Not through the XBRL APIs. companyconcept `us-gaap/DebtInstrumentFaceAmount` for CRWV
  returned 404 and the API page says the XBRL APIs describe "the entire filing entity" (dimensional facts, which is how
  each note is tagged by member, are not served). Practical routes: (a) 8-K Item 1.01/2.03 text for each issuance, e.g. CoreWeave's
  May 2025 8-K gives "9.250% per annum", maturity June 1 2030, indenture dated May 27 2025, trustee Wilmington Trust, $2.0bn, 144A,
  guarantors (VERIFIED via search results of sec.gov filing URLs); (b) the debt footnote of the latest 10-K/10-Q (inline XBRL
  member facts or R-pages); (c) Exhibit 4 indentures (form of note may carry CUSIP legends, UNVERIFIED).
- No ISIN/CUSIP in these 144A filings (not found in the 8-K), so EDGAR cannot supply identifiers; it can prove a bond exists
  and fill gaps where FIRDS has none. Join key: CIK (Cockpit US tickers map to CIK via company_tickers.json, not fetched).
- Prices: none. Licence: US-government public filings, no restriction found, UNVERIFIED this run.

### 3.4 FCA FIRDS (rank 4, UK)
- File index API works: `https://api.data.fca.org.uk/fca_data_firds_files?q=((file_type:FULINS))&from=0&size=3&sort=publication_date:desc`
  returned 8,648 hits, e.g. `download_link` = `https://data.fca.org.uk/artefacts/FIRDS/FULINS_C_20261010_01of01.zip`, `file_type`, `publication_date`.
  No size field. Per-instrument search: a guessed endpoint (`/fca_data_firds?q=...`) and the FCA reference-data HTML page both returned 403, so no
  per-LEI query found. Terms/licence UNVERIFIED; FCA says (search snippet) FIRDS publishes "next day by 9am UTC".
- Value: only for bonds that trade on UK venues and not on EU ones; HSBC Holdings plc has 32,531 D* rows in ESMA already.
- Join key: LEI.

### 3.5 OpenFIGI (optional)
- https://www.openfigi.com/api/documentation: no key needed, "25 requests per minute" mapping without key; key (free sign-up =
  needs owner sign-up) raises to 25 per 6 s and 100 jobs/request; search 5/min without key. Page is inconsistent on jobs per request (5 vs 10 without key).
- Returns figi, compositeFIGI, ticker, name, exchCode, securityType, marketSector (no coupon/maturity). US/CA ISINs embed the CUSIP
  (US21873SAB43 -> 21873SAB4), so OpenFIGI is only needed for ticker/FIGI cross-reference. Terms page not read: UNVERIFIED.

### 3.6 Exchange-native sources (Nordic, Poland, Switzerland, others)
- Nordics: VERIFIED present in FIRDS. `mic:XSTO` bond rows exist (Swedish SEK notes, SE-prefix ISINs). Oslo/Helsinki/Copenhagen
  not individually tested but they are EU/EEA regulated markets, so FIRDS-bound by law (UNVERIFIED). Euronext Oslo Bors
  sells a bond reference file (SFTP), spec marked confidential: paid/contract = excluded. Nasdaq Nordic bond list download: no free bulk found.
- Poland: VERIFIED. `isin:PL* AND gnr_cfi_code:DB*` returned 8,308 rows (incl. government bonds) on Catalyst MICs WBON and WMTF
  (mic:XWAR returned 0, so use WBON/WMTF). The GPW Catalyst home URL I guessed returned 404, so Catalyst's own list is UNVERIFIED.
- Switzerland: SIX reference data is commercial (search snippets: SIX factsheet/LSEG distribution); no free bulk list found. Swiss-only CHF bonds
  (Nestle CHF) are not in FIRDS; Nestle USD Reg S notes are (LEI 549300EAEU8YV8MQXP30 rows `USU74078...`, VERIFIED but this LEI is a name hit, issuer entity not confirmed).
- Luxembourg: XLUX rows exist in FIRDS (Siemens Financieringsmaatschappij 0.5% 2032 on XLUX, VERIFIED), so the LuxSE catalogue is not needed.

### 3.7 CIRO / SEDAR+ (Canada)
- CIRO publishes free bond trade information (price/volume) searchable by issuer name or CUSIP/ISIN (search snippets; ciro.ca
  "Corporate and Government Bond Information"): trade prints with delay, not a reference registry, and prices must stay TV/IBKR. UNVERIFIED beyond snippets.
- SEDAR+ public search shows issuer profiles/filings but not a list of outstanding debt (UNVERIFIED; BCSC page says profiles only list historical exempt distributions).
- Canadian issuers' USD/EUR bonds are caught by FIRDS if they trade in the EU; CAD domestic bonds are a gap (candidate: IBKR contract details).

### 3.8 FINRA (excluded)
- api.finra.org: VERIFIED https://developer.finra.org/docs "Every request requires an OAuth bearer token" (page says credentials);
  credential types Public/Mock/Firm/Organization; Firm/Organization are PAID (E-Bill); fees for Public not stated; sync limit 1,200 req/min/IP.
  The catalogue lists fixed-income datasets (market breadth, capped volume), no public security master. TRACE master (CAMASTER)
  is for TRACE participants (search snippet).
- Bond search (finra.org/finra-data/fixed-income/bond): requires accepting the Fixed Income User Agreement. VERIFIED terms
  (https://www.finra.org/finra-data/fixed-income/user-agreement): "for personal, non-commercial purposes only"; forbids any "robot, spider"; third-party
  terms restrict CUSIP, Moody's, Refinitiv, ICE data redistribution. Public-website redistribution is prohibited -> EXCLUDED.
- 144A trades are disseminated in TRACE since 2014-06-30, which is where the Cockpit's current US venue join comes from.

### 3.9 ANNA / DSB (excluded)
- DSB = OTC-derivatives ISIN service; "All use of the Derivatives Service Bureau requires registration"; paid tiers (2018: EUR 3,000
  to 112,500/yr; registered users free). Not a corporate-bond source. ANNA's own ISIN database is a commercial feed (UNVERIFIED).
  Exclude; ISINs already come from FIRDS/GLEIF.

## 4. Test lookups (real queries)

Cockpit baseline is only known for CRWV (2 FWB converts, per brief); other baselines were not measured here.

| Ticker | Issuer LEI used | ESMA FIRDS result | What I expected | Note |
|--------|-----------------|-------------------|-----------------|------|
| CRWV | 984500511DP2B6186053 (GLEIF) | 106 rows, at least 13 distinct ISINs in the first 60 rows: 9.25% 2030 (US21873SAB43 144A / USU2069EAA83 RegS), 9% 2031 (US21873SAC26 / USU2069EAB66), 9.75% 2031 (US21873SAG30 / USU2069EAC40, plus tap USU2069EAD23), 9.625% 2032 (US21873SAK42 / USU2069EAE06), EUR 8.5% 2032 (XS3333139288, and XS3333139528 maybe a 144A twin), converts 1.75% 2031 (US21873SAD09) and 1.75% 2032 (US21873SAH13) | the 9.25% 2030 notes ($2.0bn, confirmed by SEC 8-K text) plus later issues | about 9 bonds vs 2 today; 46 of 106 rows not read |
| F | UDSQCVRUX5BONN0VY111 (Ford Motor Credit Company LLC) | 2,801 rows (all venues, incl. terminated); first 30 rows = 16 ISINs incl. USD notes (US345397...), 144A (US34540T...), EUR/CHF/GBP/AUD notes | 100+ live notes across USD/EUR/GBP/CHF | Ford Motor Co (20S05OYHG0MQM4VUIC57) not queried; many rows are terminated, filter client-side |
| ORCL | none | not tested: my guessed LEI returned 0 rows (my guess, not a finding) and a name search was inconclusive | large USD book + EUR notes | resolve Oracle's LEI via GLEIF first |
| SIE.DE | W38RGI023J3WT1HWRP32 (Siemens AG) = 3 D* rows (old Schuldschein-type IHS, matured); TAFO772JB70PDRN5VS48 (Siemens Financieringsmaatschappij N.V.) = 1,996 rows / 1,221 rows with a maturity clause | first 100 rows = 34 distinct ISINs (EUR MTNs 2027-2044, USD Reg S 2028/2046/2047, 144A US82620KBD46, GBP) | 40-60 live | all bonds sit in the finance sub, so the parent LEI finds almost nothing: Level 2 or LEI->company map is essential. Cockpit currently picks LUXSE:XS2769892865 |
| HSBA.L | MP6I5ZYZBEU3UXPYFY54 (HSBC Holdings plc) | 32,531 D* rows (mostly structured notes/certificates) | few hundred senior/sub/AT1 bonds plus a structured-note flood | needs CFI + seniority filter; facet to count distinct ISINs timed out (504) |
| NESN.SW | 549300EAEU8YV8MQXP30 (a name hit on "Nestle", issuer identity UNVERIFIED) | name search 507 rows; USD Reg S notes `USU74078...` on STUB/STUD, e.g. 1.25% 2030 live | CHF domestic bonds + EUR/USD eurobonds | CHF SIX-only bonds are not in FIRDS |
| VOLV-B.ST | 549300HGV012CNC8JD22 (AB Volvo) = 0 D* rows; Volvo Treasury AB 549300PD69T87IGZG395 = EUR 3.375% 2029 (XS3479662234), 3.125% 2029 (XS3364827983), FRN 2028 (XS3504826440), hybrids (matured/terminated) in a 544-row name match | live EMTN book at the treasury sub | confirms LEI parent->child expansion is mandatory | SEK notes "RB VOLVO CARS" on XSTO belong to a third-party bank (LEI 529900ODI3047E2LIV03), not Volvo |

## 5. Recommended ingestion design (West)

"What bonds exist" -> FIRDS (+ GLEIF for the issuer graph). "What it trades at" -> TradingView/IBKR only. Nothing here supplies prices.

1. Company -> LEI. For each Cockpit company, get an equity ISIN LEI via (a) FIRDS equity row (`isin:<equity ISIN>` -> `lei`)
   for anything that trades in the EU, (b) GLEIF ISIN-LEI daily file (owner approval for the bulk download), (c) GLEIF fulltext
   search by legal name as a last, human-checked resort.
2. LEI -> issuer set. Build the parent->subsidiary graph with GLEIF Level 2 (`direct-children`/ultimate-parent endpoints, or
   the bulk relationship file if the owner OKs it). Better, run the graph in reverse: take the set of issuer LEIs that
   actually have D* rows in FIRDS (from the FULINS_D weekly file: 4 zip parts, one pass, owner OK needed) and walk each to its ultimate parent,
   which scales to all 16.6k companies without 459-child crawls per parent.
3. Pull bonds. For each issuer LEI: `lei:<LEI> AND gnr_cfi_code:D*`, rows<=100, `start=` paging, 1 req/s. Client-side:
   drop structured-note CFIs; keep rows where maturity >= today (or none for perps) and at least one venue row is not TERM;
   collapse venue rows to ISIN; link 144A / Reg S / registered ISINs of the same issue into one "bond family" by
   (issuer LEI, coupon, maturity); keep original `bnd_nmnl_value_total` labelled "issued", not "outstanding".
   Estimated 4,000-8,000 requests for ~2-4k issuer LEIs (one-off about 1-2 hours), then DLTINS or weekly re-pull for updates.
4. Prices. Resolve each ISIN to a TradingView symbol (the Cockpit already uses the `EXCHANGE:ISIN` form, e.g. LUXSE:XS2769892865)
   or an IBKR contract (lane L3); bonds with no TV/IBKR hit are shown as reference-only rows (coupon, maturity, issue size, "no price").
5. US gaps. For US filers whose bonds never trade in the EU, scan 8-K/10-K debt text via EDGAR (<=10 req/s, declared User-Agent)
   only for the residual list; do not parse the whole universe. CUSIPs for those come from the IBKR lane, not SEC.
6. UK-only and CAD/CHF/Nordic-domestic residuals: FCA FIRDS bulk (later), IBKR contract details; CIRO/SIX/FINRA stay out.
7. Reuse on the public site: show source "ESMA FIRDS" and "GLEIF (CC0)"; add the ESMA transformation notice; avoid publishing a
   full CUSIP database (CUSIP Global Services terms restrict redistribution; US ISINs embed the CUSIP): owner decision.

## 6. Expected coverage gain (estimate, UNVERIFIED beyond the tests above)

- Strong gain: US IG/HY issuers whose USD or EUR notes trade on EU MTFs/SIs (CoreWeave 2 -> ~9 bonds; Ford Credit large); EU/UK/Nordic
  issuers (finance subs found through LEI expansion: Siemens, Volvo); Polish Catalyst names; non-EU issuers' Reg S eurobonds.
- Not covered by this lane: bonds never admitted/traded on an EU/EEA venue (US-only 144A, SIX-only CHF, CAD domestic, Asian domestic),
  smaller names without LEI links, perpetual/hybrid detail not present.

## 7. Owner decisions needed

1. OK to download FULINS_D (4 zip parts, size unknown until HEAD) and the GLEIF Level 1/2 + ISIN-LEI files? Alternative is per-LEI queries only (no bulk).
2. OK to show reference-only bonds (no price) and to attribute ESMA/GLEIF on the page?
3. CUSIP display policy (licensing risk), see 5.7.
4. Optional: free OpenFIGI key (needs sign-up) - not required.
