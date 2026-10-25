# Bond coverage - Asia-Pacific official sources (lane L2, 2026-10-14)

Scope: FREE official sources of corporate-bond REFERENCE data (what exists: ISIN/local code, issuer, coupon, maturity,
currency, amount outstanding, listing). Prices stay TradingView/IBKR. Evidence labels: VERIFIED (URL + short quote or
observed fetch result), CONTRADICTED, UNVERIFIED. No bulk files were downloaded; no accounts, keys or logins were used.

Method limits (be aware): the only fetch tool available summarises static HTML/JSON through a small model. It cannot POST,
set Referer/cookies, send HEAD, or run JavaScript. JS-driven sites (HKEX, SGX, SZSE, chinamoney query pages, KOFIA) therefore
could not be exercised, and per-company lookups only worked where a plain GET returns JSON (Taiwan). About 54 calls were used
(37 fetches + 17 searches; the search share ran over the usual split). Hosts that pushed back: market/www.jsda.or.jp HTTP 429
after ~5 quick fetches (rate limiting is real - use >= 10 s between JSDA requests); www.jpx.co.jp 403; nseindia.com and
nsearchives timeout (Akamai-style bot filter); szse.cn and indiabondinfo.nsdl.com connection reset.

## 1. Sources ranked by value (coverage gain x ease x licence)

| # | Market | Source | Scope | Join key to a listed company | Access / auth | Licence | Status |
|---|---|---|---|---|---|---|---|
| 1 | Taiwan | TPEx OpenAPI `bond_ISSBD1..11_data` (ISSBD4 ordinary corporate, ISSBD3 financial, ISSBD5 CB/EB, ISSBD7/8 warrants, ISSBD6/9 overseas CB/bonds, ISSBD10/11 Formosa) | all bonds issued/registered via TPEx: corporate, financial, CB, Formosa, govt | IssuerCode = Taiwan company code (1303 Nan Ya, 1328 CPC, 2002 China Steel seen) | JSON GET, no key, no login; also CSV at data.gov.tw; ISSBD4 ~1.8 MB text (~1,800 recs); daily | Open Government Data License v1 (free reuse, attribution) | VERIFIED (fetched) |
| 2 | China | CFETS China Money bond basic info (interbank market: MTN, CP, SCP, PPN, financial bonds, ABS) | interbank bonds - the bulk of Chinese corporate debt | issuer full Chinese name (USCC on issuer sub-page) | web query pages, free, no login; list endpoint is JS/POST (not tested) | not stated on page; treat as "ask" | page fields VERIFIED; bulk access UNVERIFIED |
| 3 | China | SSE / SZSE bond lists (exchange-listed corporate, company, CB, ABS) + LuxSE "Gateway to China" mirror with ISIN/name filter | exchange bonds only | issuer full name = SSE/SZSE 公司全称; stock code absent | JS lists; LuxSE page is HTML with ISIN filter | LuxSE terms not read | LuxSE page VERIFIED; exchange endpoints UNVERIFIED |
| 4 | India | SEBI-mandated central corporate-bond database: Bond Central (OBPP Assoc., api.bondcentral.in) + NSDL/CDSL repository | all listed + demat corporate bonds/debentures | equity ISIN chars 1-7 (INE + 4-char issuer code) = bond ISIN chars 1-7 | free web; API existence VERIFIED by TLS cert name; endpoints UNVERIFIED | free to public per SEBI | partly VERIFIED |
| 5 | Korea | FSC "채권발행정보" via data.go.kr (source: KSD) | all registered bonds by issuer (법인등록번호 or name) | corporate registration no. 법인등록번호 / issuer name | REST XML/JSON; needs data.go.kr serviceKey (needs owner sign-up) | KOGL type 2: attribution, NO commercial use | VERIFIED (page) |
| 6 | Japan | JSDA reference statistical prices daily CSV (ES file) | publicly offered bonds with >= 5 member quotes (NOT every OTC bond) | issuer name (Japanese); no TSE code | CSV/XLS per day, no auth; 10:00 JST | copyright: reuse needs JSDA consent | file pattern VERIFIED; columns UNVERIFIED |
| 7 | Hong Kong | HKEX Full List of Securities xlsx (+ ISIN xls files) | HKEX-listed debt (stock codes 04400-04599, 05000-06029, 40000-40999) | issuer name only | static xlsx, no auth | HKEX data terms not read | file URL VERIFIED; debt rows UNVERIFIED |
| 8 | India | NSE/BSE debt filings: half-yearly "Chapter VIII ISIN" intimations and Annexure XIV-B per issuer (PDF) | per issuer: every ISIN | issuer filing = company | PDF on nsearchives.nseindia.com; bot filter | exchange filings (public) | existence VERIFIED via search |
| 9 | Singapore | SGX bond pages / API | SGX-listed bonds | issuer name | JS site; not verified | unknown | UNVERIFIED |
| 10 | Australia | ASX listed debt; ReferencePoint ASX Online B2B (Austraclear OTC A$ ISINs) | quoted debt only; OTC file is portal-gated | issuer name | no public list found; B2B file needs account | gated | page checked, no list |

## 2. Per-market findings

### Taiwan - best source: TPEx OpenAPI (https://www.tpex.org.tw/openapi/)
- Spec: https://www.tpex.org.tw/openapi/swagger.json lists `/bond_ISSBD1_data` ... `/bond_ISSBD11_data` (VERIFIED, fetched). Terms link: https://www.tpex.org.tw/web/inc/gtsm_disclaimer.php?l=zh-tw (not read).
- Endpoint meaning, observed: ISSBD1 = government bonds (first record IssuerName 中央政府, code A90105) - the English swagger label "corporate bond" is CONTRADICTED by the data. ISSBD4 = ordinary corporate bonds (BondType "4"). ISSBD3 = financial bonds, ISSBD5 = convertible/exchangeable, ISSBD6/9 = overseas CB/ordinary bonds, ISSBD7/8 = bonds with warrants, ISSBD10/11 = Formosa (international) bonds - per swagger summaries.
- 41 fields (VERIFIED on ISSBD1; identical Chinese field list on data.gov.tw ISSBD8 page https://data.gov.tw/dataset/11409): Date, IssuerCode, IssuerName, BondCode, BondType, SeriesNumber, TrancheNumber, IssueDate, MaturityDate, IssueAmount, OutstandingAmount, CouponRate, InterestBasis, CouponFrequency, ratings (bond/issuer/guarantor), ListingCountry, PrincipalRepayment, ShortName, ListingDate, TenorYear, ListingStatus, Guaranteed, PutOptionDate, Underwriter, OutstandingChangeDate, Currency, OfferingMethod, conversion terms, Trustee. No ISIN field, so TPEx BondCode must be mapped to ISIN elsewhere (GLEIF/ANNA-DSB/IBKR) or kept as a local-code ID.
- Update: daily - record Date was 20261014 (today). Licence: "政府資料開放授權條款-第1版" (data.gov.tw/dataset/11409). Rate limit: none stated; be polite.
- Lookups: 1303.TW Nan Ya Plastics - at least 3 outstanding corporate bonds in the first 100 KB of ISSBD4: B401D6 "P03南亞1" 2.04% to 2029-06-24, NT$10bn; B401DE "P07南亞1C" 1.07% to 2028-09-06, NT$2.2bn; B401DH "P08南亞1C" 0.91% to 2029-06-17, NT$1.8bn; B401DK-DP appear under issuer name "南亞" (shortened) so join on IssuerCode, not name. 2330.TW TSMC: not in the 250 KB read (file sorted by IssuerCode, ~1.8 MB total, 2330 not reached) = UNVERIFIED.
- Expected coverage gain: Taiwan 2/797 -> est. 250-450 companies (UNVERIFIED estimate; domestic NT$ bonds and CBs are the norm there). Blind spots: USD 144A/Reg S notes issued by offshore subsidiaries (ISSBD6/9/10/11 only partly cover them).
- TWSE OpenAPI (https://openapi.twse.com.tw/v1/swagger.json): no bond paths in the first 100 KB of 310 KB; not useful.

### China - best sources: CFETS (interbank) + SSE/SZSE (exchange); no bulk file confirmed
- CFETS bond basic info reference page https://www.chinamoney.com.cn/chinese/cksjcp/ (VERIFIED): fields = short/full name, bond code, ISIN, bond type, issue/maturity dates, trading market, circulating volume (亿), currency, guarantor, embedded options; issuer details, coupons and ratings sit in separate sections; the page itself says "暂列部分字段". Source label "CMDR货币网". Download/export and terms: not stated. The query list uses a JS/POST endpoint (known only from general knowledge; UNVERIFIED) - needs a headless-browser capture, which the project already has for TradingView.
- ChinaBond (CCDC, chinabond.com.cn): described as the PBoC-designated disclosure platform for the interbank market (App Store listing, search snippet) - issue disclosure docs; query pages not tested. Shanghai Clearing House (shclearing.com.cn): not tested.
- SSE: https://bond.sse.com.cn/bridge/information/ is the issuance-project PIPELINE (filters incl. 公募/私募/ABS, issuer, size band), NOT a list of outstanding bonds; no export button on it (VERIFIED). The outstanding-bond list lives on other SSE pages/query API (UNVERIFIED). SZSE https://www.szse.cn/market/bond/list/index.html: connection reset (UNVERIFIED); SZSE English page says listed bonds mainly "treasury bonds, credit bonds and convertible bonds".
- LuxSE: https://www.luxse.com/gateway-to-china/bonds-on-chinese-exchanges/chinese-bonds - "A comprehensive list of Chinese domestic bonds listed and traded on Chinese exchanges" with filter "ISIN, Date, name" (VERIFIED); no download link seen; sibling page /gateway-to-china/cibm lists "Bonds traded on China interbank Bond Market (CIBM)". Terms not read. Possible shortcut because it carries ISINs.
- Join key: issuer legal Chinese name (match SSE/SZSE 公司全称; TV's English name will not match) or USCC; LEI via the L4 GLEIF join is the cleaner route. A-share bonds carry no stock code.
- Lookups (601857 PetroChina, 600519 Moutai, 300750 CATL): none could be run (JS/POST-only). UNVERIFIED. Moutai is known to issue no bonds (general knowledge) - a useful negative control.
- Expected gain: China 13/5,057 -> est. 700-1,200 companies (UNVERIFIED; listed-issuer MTN/CP/corporate bonds/CBs are common among larger A-shares).

### Japan - best source: JSDA ES daily CSV; CONTRADICTION on coverage
- File listing page https://www.jsda.or.jp/en/statistics/bonds/prices/ (VERIFIED): `files/2026/ES261014.csv` (also .xls), Rating Matrix `ER261014.csv`; posted 10:00 JST each business day; prices are 3 pm quotes dated next business day. Headers/format docs: csvdata_format.pdf, csvheaderotc_eigo.xlsx (all returned 429 - field list UNVERIFIED).
- Coverage claim "lists every OTC bond" is CONTRADICTED: Japanese glossaries (Nomura/Daiwa via search) say only publicly offered bonds with reports from 5 or more member firms are included ("協会員5社以上から報告のあった銘柄が対象"). Smaller/private bonds and many bank-guaranteed or retail deals are absent. Count per file: UNVERIFIED.
- Terms: https://www.jsda.or.jp/en/copyright/ - reuse "prohibited without prior consent" (reproduction of site contents). Facts such as ISIN/coupon/maturity may be freely usable but displaying JSDA files wholesale needs written consent: ask owner to approve an email to JSDA before publishing derived lists.
- Prices ARE in the ES file (average/median yield and price): record only; must not be used under the TradingView/IBKR price rule.
- Other: JPX bond pages 403 from this tool (www.jpx.co.jp/english/listing/others/bonds/ - UNVERIFIED); JGB base price retired 2025-12-30 (jpx.co.jp bonds-price page). EDINET (FSA) annual-report 社債明細表 carries each company's full bond schedule but the API needs a free key (needs owner sign-up). JASDEC has no public list.
- Join key: issuer name in Japanese -> TSE company name / LEI. No securities-code field known.
- Lookups (7203 Toyota, 6501 Hitachi): not possible without downloading the daily file. UNVERIFIED.
- Expected gain: Japan 37/1,464 -> est. 300-500 (UNVERIFIED), mainly large issuers.

### India - best source: SEBI central corporate-bond database / Bond Central; NSE+BSE filings as fallback
- SEBI centralized database mandated by NSDL+CDSL (2013): free, public (search snippet of exchange circular: "without paying any kind fees or charges"). CDSL page https://www.cdslindia.com/CorporateBond/introduction.html: "CDSL has given complete information on the Indian corporate debt instruments" (last updated July 2020; no search/field/download detail given).
- Bond Central (launched 2025-02-27, built by OBPP Association with exchanges/depositories): "accessible free of cost" (moneylife.in article https://moneylife.in/article/sebi-launches-bond-central-a-centralised-database-portal-for-corporate-bonds/76518.html). https://bondcentral.in/ is a JS shell; `www.bondcentral.in` TLS cert lists only "DNS:api.bondcentral.in" (VERIFIED), i.e. a backend API exists; its schema, auth and terms are UNVERIFIED. https://www.indiabondinfo.nsdl.com/ connection reset (UNVERIFIED).
- NSE/BSE: nseindia.com pages and DEBT.csv timed out (bot filter) - no access verified. VERIFIED by search: issuers upload "Chapter VIII ISIN" half-yearly intimations and "Annexure XIV-B" centralized-database filings to nsearchives.nseindia.com/content/debt/WDM/*.pdf; the annexure carries ISIN, allotment/listing dates, quantity, exchange. These are the complete per-issuer ISIN lists but are heterogeneous PDFs.
- Join key: ISIN chars 1-7 (INE + issuer code) shared between a company's equity and its debentures (security-type digits 8-9 differ) - from general knowledge of the NSDL ISIN scheme, UNVERIFIED but standard. Cockpit needs equity ISINs (TV provides ISIN).
- Lookups (HDFCBANK, LT): none run. UNVERIFIED.
- Expected gain: India 22/1,107 -> est. 300-450 (UNVERIFIED): banks, NBFCs, PSUs and large corporates issue listed NCDs.

### Korea - best source: FSC bond issuance API (KSD data), but licence and key block it
- https://www.data.go.kr/catalog/15043421/openapi.json = "금융위원회_채권발행정보" (VERIFIED): three operations (issues by issuer, issue/maturity by bond type, principal+interest); queries by 기준일자, 법인등록번호, 채권발행인명; fields incl. 발행금액, 표면이율, 금리구분, 발행통화, 만기일; updated daily after 1 pm next business day. Licence KOGL type 2: "출처표시 + 상업적 이용금지" and commercial users need an information-use contract with KSD (portal@ksd.or.kr). Needs a data.go.kr serviceKey = account sign-up -> needs owner sign-up; approval mode and daily cap not stated. Per-issuer query model means ~600 calls (one per company) - cheap.
- Related: "금융위원회_사회적채권정보" (https://www.data.go.kr/data/15124847/openapi.do) social bonds only, REST JSON/XML, free auto-approved (search snippet).
- Not verified (JS/frameset): KOFIA Bond Information Service https://www.kofiabond.or.kr (frameset; main frame /html/MAIN.html), KRX bond market bond.krx.co.kr / KRX data (data.krx.co.kr download may require membership), KSD SEIBro (open platform API reported in 2019 press; current scope unknown). DART OpenAPI (free key, needs owner sign-up) has debt-security issuance filings (general knowledge, UNVERIFIED).
- Join key: 법인등록번호 (13-digit) is available from DART company info (key needed); otherwise issuer name vs KIND listed-company names. KRX issuer code inside the ISIN (KR6 + issuer code) is UNVERIFIED.
- Lookups (005930, 005380): none run. UNVERIFIED.
- Expected gain: Korea 7/600 -> est. 200-300 (UNVERIFIED), but only if the owner accepts the non-commercial licence and signs up.

### Hong Kong - best source: HKEX Full List of Securities (+ ISIN xls)
- Page https://www.hkex.com.hk/Services/Trading/Securities/Securities-Lists?sc_lang=en links (VERIFIED): `/eng/services/trading/securities/securitieslists/ListOfSecurities.xlsx` (Full List of Securities), `.../ISINs-assigned-by-HKEX/isinsehk.xls`, `.../ISINs-assigned-by-Other-Numbering-Agencies/isino.xls`. Whether the xlsx has debt rows is UNVERIFIED (page text does not say). Debt stock-code ranges per HKEX plan MDD22034: "04400-04599, 05000-06029, 40000-40999" (professional-only block 40000+); RMB debt uses 8xxxx.
- The debt page https://www.hkex.com.hk/Products/Securities/Debt-Securities/List-Of-Debt-Securities is a JS shell stamped "Updated 09 Aug 2017"; the Market Data debt page also loads dynamically; no files. Contact: debt@hkex.com.hk.
- Fields expected in the xlsx (from general knowledge, UNVERIFIED): stock code, name (often encodes issuer, coupon, maturity), board lot, currency, ISIN. No amount outstanding. HKMA CMU: member-gated; not tested.
- Join key: issuer name inside the security name only; parent/finance-subsidiary mapping needs LEI.
- Lookups (0005 HSBC, 1398 ICBC): not possible without downloading the xlsx. UNVERIFIED. Note most HK/China issuers sell Reg S/144A notes that list in Singapore, Luxembourg or Ireland, not HKEX.
- Expected gain: HK 32/1,001 -> est. 80-200 (UNVERIFIED).

### Singapore - UNVERIFIED
- Searches found no SGX bond-list file or API; SGX bond pages are JS. MAS covers only SGS/T-bills. Needs a headless-browser probe of sgx.com bond screens (the project has CDP tooling).
- Lookups (D05, C38U): none. Expected gain small: 7/203 -> maybe 20-40 (UNVERIFIED), because DBS/CapitaLand notes are largely SGX- or Reg S-listed MTNs.

### Australia - weak
- https://www.asx.com.au/issuers/debt-securities/listed-debt-securities has no list - only the listing guide PDF https://www.asx.com.au/content/dam/asx/documents/listings/debt-listing-guide.pdf (VERIFIED). The reference file (weekly CSV of "Austraclear OTC A$ wholesale debt securities ISIN data") is on the ASX Online B2B portal per https://www.asxonline.com/content/dam/asxonline/public/documents/ReferencePoint/referencepoint-master-list-manual.pdf (search snippet) = account-gated, excluded. LSEG ASX debt data is paid, excluded.
- Unchecked pages: https://www.asx.com.au/content/asx/home/markets/market-resources/isin-services.html and asx-codes-and-descriptors.html.
- BHP: bonds are mostly OTC/global (USD ones already via FINRA in the US join). Expected gain 38/354 -> +10-30 at most (UNVERIFIED); consider issuer annual-report debt notes or IBKR.

## 3. Recommended ingestion design
1. Bond master keyed by ISIN (fallback: market prefix + local bond code, e.g. TW:B401D6). Columns: isin, local_code, issuer_name_local, issuer_key (company code / INE prefix / LEI / name), coupon, maturity, currency, amount_out, venue, source, source_url, as_of, redistributable flag, price=null (prices only from TV/IBKR).
2. Company join order: market key (Taiwan IssuerCode = company code; India INE+issuer-code prefix of equity ISIN) -> LEI from the L4 GLEIF probe -> normalised legal-name match with a hand alias table (reuse the competitor-chip resolver pattern). Always keep unmatched issuers in a review file.
3. Waves by value/effort: (a) Taiwan TPEx - JSON GET, no key, ready now: ISSBD3/4/5/6/7/8/9/10/11, daily, one detached job with checkpoint; (b) India - capture Bond Central / NSDL XHR with the existing headless-browser puller, ISIN-prefix join; (c) China - CFETS + SSE/SZSE list capture the same way (or LuxSE ISIN list), name/USCC/LEI join; (d) Japan JSDA ES daily file after consent decision; (e) HK xlsx; (f) Korea once the key is signed up; (g) Singapore, Australia last.
4. Politeness: <= 1 req/s per host, 10 s+ on jsda.or.jp and nseindia.com (429/bot filter), exponential backoff, cache by source date; weekly refresh is enough except TPEx (daily).
5. Publication: data may publish (data-always-publishes rule); UI changes wait for the owner. Show unpriced bonds as reference-only rows ("no TV/IBKR price"). Store licence per source so JSDA/KSD-derived rows can be hidden or reduced to counts if consent is not granted.
6. QA: company-count per market vs baseline; spot lists (Nan Ya bonds above are a ready test vector); duplicate ISIN check across sources.

## 4. Owner decisions needed
- Approve bulk downloads: TPEx ISSBD files (a few MB), HKEX xlsx, one JSDA ES day (size unknown) for structure check.
- Sign-ups (free, owner): data.go.kr serviceKey (Korea), DART key, EDINET key (Japan). Accept KOGL type 2 non-commercial limit for Korea or skip.
- Written permission request to JSDA (copyright) before showing JSDA-derived data.
- Nothing here is paid; ASX B2B and LSEG are excluded.
