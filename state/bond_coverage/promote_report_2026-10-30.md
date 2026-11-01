# Bond-source promotion 2026-10-30 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 c40e68ad, 3724 rows; web_public equal: False). Control (the sources live before this run, no candidate): 47,479 bonds, pack rows 3,725, losses {'dual_line': 10, 'matured': 24, 'moved': 14}, unexplained 14, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 47,588 bonds / 3,730 companies (control 47,479 bonds / 3,725 rows: the sources as they stood when this unit was judged); pack rows 3,724 (live) -> 3,730; losses 63 {'dual_line': 10, 'matured': 24, 'merged_twin': 8, 'capped': 4, 'dropped:missing': 3, 'moved': 14}; FIRDS bonds 31,076, attribution errors 0 (control 0).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,565 | 1,569 | 22,413 | 22,466 |
| China | 450 | 446 | 1,980 | 1,972 |
| Taiwan | 236 | 236 | 1,339 | 1,337 |
| UK | 131 | 133 | 1,815 | 1,809 |
| Canada | 129 | 128 | 1,020 | 1,020 |
| Hong Kong | 113 | 118 | 954 | 972 |
| France | 104 | 104 | 2,994 | 3,005 |
| Switzerland | 89 | 89 | 1,178 | 1,176 |
| Germany | 87 | 87 | 2,169 | 2,178 |
| Australia | 63 | 63 | 1,037 | 1,040 |
| Norway | 64 | 63 | 895 | 893 |
| Italy | 54 | 54 | 1,218 | 1,222 |
| Singapore | 48 | 48 | 304 | 305 |
| Spain | 41 | 42 | 517 | 518 |
| Korea | 33 | 33 | 638 | 637 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 26 | 26 | 215 | 212 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3694 rows/entries, md5 30599a9a)

- gate: 1 unexplained losses vs the live pack

Candidate: master 47,496 bonds / 3,726 companies (control 47,479 bonds / 3,725 rows: the sources as they stood when this unit was judged); pack rows 3,724 (live) -> 3,726; losses 98 {'dual_line': 53, 'matured': 23, 'capped': 8, 'dropped:missing': 1, 'moved': 13}; FIRDS bonds 30,970, attribution errors 0 (control 0).

### New unexplained losses (1)

- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,565 | 1,567 | 22,413 | 22,258 |
| China | 450 | 446 | 1,980 | 1,969 |
| Taiwan | 236 | 238 | 1,339 | 1,354 |
| UK | 131 | 131 | 1,815 | 1,802 |
| Canada | 129 | 128 | 1,020 | 1,162 |
| Hong Kong | 113 | 117 | 954 | 970 |
| France | 104 | 104 | 2,994 | 2,995 |
| Switzerland | 89 | 89 | 1,178 | 1,173 |
| Germany | 87 | 87 | 2,169 | 2,168 |
| Norway | 64 | 63 | 895 | 894 |
| Italy | 54 | 54 | 1,218 | 1,217 |
| Korea | 33 | 33 | 638 | 635 |
| Netherlands | 26 | 26 | 215 | 214 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53845 rows/entries, md5 cc2bcab5), ibkr_giants.json (259013 rows/entries, md5 817906b5)

- gate: 3 unexplained losses vs the live pack

Candidate: master 47,617 bonds / 3,725 companies (control 47,479 bonds / 3,725 rows: the sources as they stood when this unit was judged); pack rows 3,724 (live) -> 3,725; losses 304 {'dual_line': 10, 'merged_twin': 78, 'capped': 175, 'matured': 24, 'moved': 17}; FIRDS bonds 30,944, attribution errors 0 (control 0).

### New unexplained losses (3)

- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,565 | 1,567 | 22,413 | 22,450 |
| China | 450 | 446 | 1,980 | 1,973 |
| UK | 131 | 131 | 1,815 | 1,812 |
| Canada | 129 | 128 | 1,020 | 1,015 |
| Hong Kong | 113 | 117 | 954 | 972 |
| France | 104 | 104 | 2,994 | 3,000 |
| Japan | 101 | 101 | 2,120 | 2,137 |
| Sweden | 100 | 100 | 1,095 | 1,096 |
| Switzerland | 89 | 89 | 1,178 | 1,179 |
| Germany | 87 | 87 | 2,169 | 2,172 |
| Australia | 63 | 63 | 1,037 | 1,039 |
| Norway | 64 | 63 | 895 | 898 |
| Italy | 54 | 54 | 1,218 | 1,217 |
| Spain | 41 | 42 | 517 | 546 |
| Korea | 33 | 33 | 638 | 641 |
| Netherlands | 26 | 26 | 215 | 214 |
| Denmark | 25 | 25 | 693 | 695 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

