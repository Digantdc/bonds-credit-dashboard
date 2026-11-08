# Bond-source promotion 2026-11-07 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 d9e59e8b, 3718 rows; web_public equal: False). Control (the sources live before this run, no candidate): 46,065 bonds, pack rows 3,721, losses {'merged_twin': 275, 'dropped:missing': 360, 'dual_line': 15, 'moved': 130, 'matured': 8, 'capped': 53, 'dropped:under_usd50m': 2}, unexplained 492, FIRDS attribution errors 1.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 46,132 bonds / 3,725 companies (control 46,065 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,725; losses 856 {'merged_twin': 281, 'capped': 57, 'dropped:missing': 363, 'dual_line': 15, 'moved': 130, 'matured': 8, 'dropped:under_usd50m': 2}; FIRDS bonds 31,019, attribution errors 1 (control 1).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,560 | 20,904 | 20,913 |
| China | 442 | 444 | 1,937 | 1,942 |
| Taiwan | 235 | 236 | 1,336 | 1,414 |
| India | 207 | 208 | 2,388 | 2,432 |
| Canada | 135 | 135 | 1,030 | 1,025 |
| UK | 132 | 133 | 1,813 | 1,810 |
| Hong Kong | 111 | 112 | 965 | 967 |
| France | 105 | 105 | 3,002 | 3,010 |
| Japan | 101 | 101 | 2,076 | 2,078 |
| Sweden | 100 | 99 | 1,094 | 1,092 |
| Switzerland | 89 | 89 | 1,166 | 1,167 |
| Germany | 87 | 87 | 2,180 | 2,185 |
| Australia | 65 | 65 | 1,049 | 1,052 |
| Norway | 64 | 64 | 897 | 895 |
| Italy | 54 | 54 | 1,213 | 1,216 |
| Singapore | 48 | 48 | 303 | 304 |
| Korea | 33 | 33 | 632 | 635 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 27 | 26 | 215 | 213 |
| Denmark | 25 | 25 | 694 | 692 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->93; BMW.DE 82->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 1 unexplained losses vs the live pack

Candidate: master 46,087 bonds / 3,724 companies (control 46,065 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,724; losses 908 {'merged_twin': 274, 'dropped:missing': 361, 'dual_line': 66, 'capped': 61, 'moved': 129, 'listed_child': 7, 'matured': 8, 'dropped:under_usd50m': 2}; FIRDS bonds 30,914, attribution errors 0 (control 1).

### New unexplained losses (1)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,558 | 20,904 | 20,758 |
| China | 442 | 443 | 1,937 | 1,938 |
| Taiwan | 235 | 240 | 1,336 | 1,435 |
| India | 207 | 208 | 2,388 | 2,432 |
| Canada | 135 | 135 | 1,030 | 1,149 |
| UK | 132 | 132 | 1,813 | 1,807 |
| Hong Kong | 111 | 112 | 965 | 966 |
| France | 105 | 105 | 3,002 | 3,004 |
| Japan | 101 | 101 | 2,076 | 2,071 |
| Sweden | 100 | 99 | 1,094 | 1,093 |
| Switzerland | 89 | 89 | 1,166 | 1,164 |
| Germany | 87 | 87 | 2,180 | 2,181 |
| Norway | 64 | 64 | 897 | 896 |
| Italy | 54 | 54 | 1,213 | 1,211 |
| Spain | 42 | 41 | 516 | 515 |
| Korea | 33 | 33 | 632 | 633 |
| Netherlands | 27 | 26 | 215 | 215 |
| Denmark | 25 | 25 | 694 | 692 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->93; BMW.DE 82->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53845 rows/entries, md5 cc2bcab5), ibkr_giants.json (259013 rows/entries, md5 817906b5)

- gate: 14 unexplained losses vs the live pack

Candidate: master 46,191 bonds / 3,723 companies (control 46,065 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,723; losses 1159 {'capped': 236, 'merged_twin': 355, 'moved': 144, 'dropped:missing': 360, 'dual_line': 54, 'matured': 8, 'dropped:under_usd50m': 2}; FIRDS bonds 30,886, attribution errors 1 (control 1).

### New unexplained losses (14)

- 005490.KS `US73730EAH62` 4.5% 16-JAN-2031: **moved** -> PKX (tv_family)
- 005490.KS `US73730EAE32` 5.875% 17-JAN-2033: **moved** -> PKX (tv_family)
- 015760.KS `XS3219365635` 4% 04-MAY-2031: **moved** -> KEP (ibkr_family)
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 601155.SS `XS3099012406` 11.88% 26-JUN-2028: **moved** -> 1030.HK (ibkr_family)
- 7267.T `US02665WGE57` HNDA Float 07/09/27 BOND · 09-JUL-2027: **moved** -> HMC (ibkr_family)
- AVB `US26884ABH59` 4% 01-AUG-2047: **moved** -> EQR (ibkr_family)
- DKL `US24665FAG72` 6.875% 01-JUN-2034: **moved** -> DK (ibkr_family:firds_disagrees)
- OXY `US674599DU67` 7.95% 15-APR-2029: **moved** -> APC (ibkr_family:firds_disagrees)
- OXY `US674599DX07` 7.5% 01-NOV-2096: **moved** -> APC (ibkr_family:firds_disagrees)
- SKYD `US92553PAZ53` 4.85% 15-DEC-2034: **moved** -> PSKY (ibkr_family:firds_disagrees)
- SKYD `US92553PAC68` 6.75% 05-OCT-2037: **moved** -> PSKY (ibkr_family:firds_disagrees)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,560 | 20,904 | 20,936 |
| China | 442 | 443 | 1,937 | 1,966 |
| Taiwan | 235 | 236 | 1,336 | 1,416 |
| India | 207 | 208 | 2,388 | 2,432 |
| Canada | 135 | 134 | 1,030 | 1,006 |
| UK | 132 | 132 | 1,813 | 1,814 |
| Hong Kong | 111 | 113 | 965 | 944 |
| France | 105 | 105 | 3,002 | 3,007 |
| Japan | 101 | 101 | 2,076 | 2,094 |
| Sweden | 100 | 99 | 1,094 | 1,094 |
| Switzerland | 89 | 89 | 1,166 | 1,170 |
| Germany | 87 | 87 | 2,180 | 2,184 |
| Australia | 65 | 65 | 1,049 | 1,051 |
| Norway | 64 | 64 | 897 | 900 |
| Italy | 54 | 54 | 1,213 | 1,211 |
| Spain | 42 | 42 | 516 | 544 |
| Korea | 33 | 33 | 632 | 636 |
| Netherlands | 27 | 26 | 215 | 215 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->93; BMW.DE 82->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->15; EQR 12->13; 600036.SS 6->6; ROL 1->1

