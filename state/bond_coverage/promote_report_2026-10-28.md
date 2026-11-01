# Bond-source promotion 2026-10-28 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 48ef6912, 3724 rows; web_public equal: True). Control (the sources live before this run, no candidate): 47,522 bonds, pack rows 3,724, losses {'matured': 9, 'moved': 8, 'dropped:under_usd50m': 1, 'capped': 1, 'dual_line': 1}, unexplained 9, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 47,632 bonds / 3,729 companies (control 47,522 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,724 (live) -> 3,729; losses 38 {'capped': 8, 'matured': 9, 'merged_twin': 8, 'moved': 8, 'dropped:missing': 3, 'dropped:under_usd50m': 1, 'dual_line': 1}; FIRDS bonds 31,095, attribution errors 0 (control 0).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,560 | 1,567 | 22,411 | 22,479 |
| China | 450 | 451 | 1,981 | 1,984 |
| Taiwan | 236 | 236 | 1,342 | 1,339 |
| UK | 131 | 133 | 1,815 | 1,822 |
| Canada | 135 | 129 | 1,028 | 1,021 |
| Hong Kong | 113 | 113 | 956 | 955 |
| France | 104 | 104 | 2,996 | 3,004 |
| Japan | 101 | 101 | 2,121 | 2,120 |
| Switzerland | 89 | 89 | 1,178 | 1,181 |
| Germany | 87 | 87 | 2,172 | 2,179 |
| Norway | 63 | 64 | 895 | 894 |
| Australia | 63 | 63 | 1,037 | 1,040 |
| Italy | 54 | 54 | 1,219 | 1,223 |
| Singapore | 48 | 48 | 304 | 305 |
| Korea | 33 | 33 | 639 | 640 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 26 | 26 | 215 | 213 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3694 rows/entries, md5 30599a9a)

- gate: 1 unexplained losses vs the live pack

Candidate: master 47,538 bonds / 3,726 companies (control 47,522 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,724 (live) -> 3,726; losses 72 {'matured': 9, 'capped': 9, 'dropped:missing': 1, 'dual_line': 44, 'moved': 8, 'dropped:under_usd50m': 1}; FIRDS bonds 30,988, attribution errors 0 (control 0).

### New unexplained losses (1)

- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,560 | 1,565 | 22,411 | 22,270 |
| China | 450 | 450 | 1,981 | 1,980 |
| Taiwan | 236 | 238 | 1,342 | 1,355 |
| Canada | 135 | 129 | 1,028 | 1,163 |
| Hong Kong | 113 | 113 | 956 | 954 |
| France | 104 | 104 | 2,996 | 2,994 |
| Japan | 101 | 101 | 2,121 | 2,120 |
| Germany | 87 | 87 | 2,172 | 2,169 |
| Norway | 63 | 64 | 895 | 895 |
| Italy | 54 | 54 | 1,219 | 1,218 |
| Korea | 33 | 33 | 639 | 638 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53898 rows/entries, md5 a4f87320), ibkr_giants.json (259863 rows/entries, md5 100d20b6)

- gate: 3 unexplained losses vs the live pack

Candidate: master 47,660 bonds / 3,724 companies (control 47,522 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,724 (live) -> 3,724; losses 286 {'merged_twin': 85, 'capped': 179, 'matured': 9, 'moved': 11, 'dropped:under_usd50m': 1, 'dual_line': 1}; FIRDS bonds 30,962, attribution errors 0 (control 0).

### New unexplained losses (3)

- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,560 | 1,565 | 22,411 | 22,463 |
| China | 450 | 450 | 1,981 | 1,984 |
| Taiwan | 236 | 236 | 1,342 | 1,341 |
| UK | 131 | 131 | 1,815 | 1,825 |
| Canada | 135 | 129 | 1,028 | 1,016 |
| France | 104 | 104 | 2,996 | 2,999 |
| Japan | 101 | 101 | 2,121 | 2,137 |
| Sweden | 100 | 100 | 1,095 | 1,096 |
| Switzerland | 89 | 89 | 1,178 | 1,184 |
| Germany | 87 | 87 | 2,172 | 2,173 |
| Norway | 63 | 64 | 895 | 899 |
| Australia | 63 | 63 | 1,037 | 1,039 |
| Italy | 54 | 54 | 1,219 | 1,218 |
| Spain | 41 | 41 | 517 | 545 |
| Korea | 33 | 33 | 639 | 644 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

