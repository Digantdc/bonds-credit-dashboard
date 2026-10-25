# B2 APAC registries lane — checkpoint (resume from here)

Module: pipeline/apac_bonds.py (one fetcher per market) · tests: tests/test_apac_bonds.py (fixtures tests/fixtures/apac/)
Output: data/bond_sources/<market>.json (contract in the brief / BOND_COVERAGE_STATE.md Design).
Python: /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 · <=1 req/s/host · no bulk files (list below).

## Progress
- 2026-10-14: lane started. Order: Taiwan -> India -> China -> HK -> Japan -> Korea -> SG/AU.
- 2026-10-14 17:10: all fetchers built + 23 offline tests pass; only the China SSE crawl is still running.

## Market status
- TAIWAN DONE (verified): TPEx OpenAPI bond_ISSBD2-10 + tpex_international_bond_issue_{org,investor}; 3,679 live
  bonds, 235 Taiwan companies (baseline 2) + foreign Formosa issuers by strict EN name (eu_bonds.match_strict).
  TSMC 2330: 79 bonds. ISIN = TW000+code(6, 0-padded)+check (verified isin.twse.com.tw). Ccy codes 1=TWD 2=USD.
  Codes: ListingStatus 2 listed/5 unlisted/4 overseas; OfferingMethod 5 private/8 professional; Guaranteed 1,6 bank.
- INDIA DONE (verified): Bond Central api.bondcentral.in/securities/?page=N&size=100 (public JSON, 256 pages,
  ~5 min). Page 19 at size 100 -> HTTP 500 (bad record): split 100->10->1, 20 records unreadable. 15,439 live,
  192 companies (baseline 22). HDFCBANK 39, LT 4. Join ISIN[:7] + exact-name fallback. issue_size is INR.
- CHINA (in progress): CFETS chinamoney list POST /ags/ms/cm-u-bond-md/BondMarketInfoList2 needs bondType and
  403s after ~2 calls (WAF) ; BondDetailInfo redacts issuer/ISIN/coupon -> CFETS NOT USED (recorded).
  SSE query.sse.com.cn/sseQuery/commonSoaQuery.do sqlId=CP_ZQ_ZQLB (BOND_TYPE filter, pageSize 100 OK) gives
  ISSUE_OWNER (issuer full name), FACE_RATE, END_DATE, ISSUE_VALUE: public corp 21,029, private 28,537, sub 308.
  SSE company list sqlId COMMON_SSE_CP_GPJCTPZ_GPLB_GP_L (type=inParams, STOCK_TYPE 1/8) has FULL_NAME.
  SZSE www.szse.cn/api/report/ShowReport/data?SHOWTYPE=JSON&CATALOGID=<id>&TABKEY=tab1&PAGENO=n (20/page):
  1277 CB list (txtDate) + 1277_detail&DM=code (kzzqdm = stock code); cpml_zq_gsz 1559 / ints 1615 / cxpz 1189 /
  cjz / cpxx / intskjh (short name only, no issuer). SZSE full names: /api/report/index/companyGeneralization?secCode=.

- HONG KONG DONE (verified): hkexwidget getdebtfilter (1,311 debt securities; prices in it ignored) + getequityquote
  per code (issuer_name, ISIN 100%, amt_os, coupon, expiry) using the public page token (LabCI.getToken). 1,311 live,
  67 companies (40 HK + 26 China A-share parents of HK/London branches + ...). Offshore incorpin -> 'Hong Kong';
  PRC/HK issuer never joins a non-HK/China company (New Hope Group != NHC.AX). Known soft joins: Yankuang Group
  -> 1171.HK (parent vs listed sub). Gov/HKMA/CDB/State Grid/Sinopec Group stay unjoined (unlisted parents).
- CHINA PARTIAL (interim china.json 17:09): 7,818 live bonds, 412 companies (baseline 13). Sources: SSE CP_ZQ_ZQLB
  (ISSUE_OWNER = company full name from SSE list / SZSE companyGeneralization, 5,125 names cached), SZSE product
  lists (short-name core >= 3 chars, flag abbr_match), SZSE CBs 135/138 joined via conversion stock code (1277_detail
  needs &date=<list date>, else 2017 snapshot). PetroChina 601857 / CATL 300750: 0 so far (their bonds are interbank
  MTNs = CFETS, not used; SSE pages still crawling). SSE throttles: 25-row pages, HOST_GAP 3 s, ~12 s/page.
  Crawl STILL RUNNING detached (logs/apac_bonds_china.log): SSE corporate 178/842 pages, private 0/1142 -> ~6 h;
  it rewrites data/bond_sources/china.json when done. To stop early: pkill -f "apac_bonds.py china", then
  `python3 pipeline/apac_bonds.py china --offline` (meta.stats.incomplete lists the gaps).
  The running process predates the 0644 fix: after it ends, rerun `china --offline` (same data, current code).
- JAPAN DONE: JPX TOKYO PRO-BOND Market listed issues page = 72 issues (mostly JICA/JFM agencies); 3 companies
  (8697.T JPX Group, INGA.AS, ISP.MI). TSE has NO listed CBs ("No such issues currently"). JSDA (consent) and
  EDINET (owner key) are the only real Japan sources -> owner decision.
- SINGAPORE DONE: api.sgx.com/securities/v1.1?params=nc,n,type -> 15 retailbonds; 4 companies (TQ5, ADN, NR7,
  5GD) via hand table SG_ISSUER. Wholesale SGX bonds: no public list.
- KOREA BLOCKED: data.krx.co.kr getJsonData.cmd answers HTTP 400 "LOGOUT" (login required = owner sign-up);
  FSC data.go.kr API needs serviceKey (owner sign-up, KOGL-2 non-commercial). KOFIA = frameset/JS; SEIBro
  (KSD, WebSquare XML) untested. No fetcher.
- AUSTRALIA: nothing public (ASX listed-debt list absent; ReferencePoint B2B gated). No fetcher.

## Bulk files needing owner approval (none downloaded)
- HKEX ListOfSecurities.xlsx, 1,356,987 bytes (HEAD 2026-10-14): not needed now (widget API used); alternative.
- JSDA ES<yymmdd>.csv daily reference prices: needs JSDA written consent first (copyright); path unverified (404
  on guessed URLs).
- TPEx ISSBD CSVs on data.gov.tw: not needed (same data via the OpenAPI JSON).

## Resume / rerun
- One market: python3 pipeline/apac_bonds.py <market> (cached raw under state/bond_coverage/apac_cache/<m>/;
  pages <= 20 h old are reused; --offline = cache only). Long ones detached: nohup ... > logs/apac_bonds_<m>.log.
- Tests: python3 -m pytest -q tests/test_apac_bonds.py (23 offline tests, fixtures tests/fixtures/apac/).
