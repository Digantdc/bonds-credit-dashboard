# Bond-source promotion 2026-11-03 - firds: HELD, taiwan: HELD, india: PROMOTED, hongkong: PROMOTED, japan: PROMOTED, singapore: PROMOTED, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 528aad9f, 3718 rows; web_public equal: True). Control (the sources live before this run, no candidate): 46,003 bonds, pack rows 3,717, losses {'dual_line': 98, 'dropped:missing': 3670, 'matured': 36, 'merged_twin': 1388, 'moved': 10, 'capped': 54, 'dropped:under_usd50m': 1, 'listed_child': 3}, unexplained 3681, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 46,071 bonds / 3,721 companies (control 46,003 bonds / 3,717 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,721; losses 5270 {'dual_line': 98, 'dropped:missing': 3673, 'matured': 36, 'merged_twin': 1395, 'moved': 10, 'capped': 54, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 31,037, attribution errors 0 (control 0).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,563 | 22,116 | 20,877 |
| China | 448 | 441 | 1,971 | 1,936 |
| UK | 130 | 133 | 1,814 | 1,815 |
| Canada | 131 | 131 | 1,027 | 1,108 |
| Hong Kong | 113 | 118 | 950 | 982 |
| France | 104 | 105 | 2,998 | 3,003 |
| Japan | 101 | 101 | 2,120 | 2,119 |
| Sweden | 100 | 100 | 1,095 | 1,092 |
| Switzerland | 89 | 89 | 1,173 | 1,167 |
| Germany | 87 | 87 | 2,169 | 2,179 |
| Australia | 63 | 64 | 1,037 | 1,052 |
| Norway | 63 | 63 | 894 | 896 |
| Italy | 54 | 54 | 1,216 | 1,217 |
| Spain | 42 | 41 | 518 | 514 |
| Korea | 33 | 33 | 635 | 632 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 26 | 26 | 214 | 211 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 1 unexplained losses vs the live pack

Candidate: master 46,023 bonds / 3,721 companies (control 46,003 bonds / 3,717 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,721; losses 5279 {'dual_line': 105, 'dropped:missing': 3671, 'matured': 36, 'merged_twin': 1388, 'moved': 10, 'capped': 65, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 30,929, attribution errors 0 (control 0).

### New unexplained losses (1)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,561 | 22,116 | 20,723 |
| China | 448 | 441 | 1,971 | 1,933 |
| Taiwan | 235 | 239 | 1,336 | 1,357 |
| UK | 130 | 132 | 1,814 | 1,811 |
| Canada | 131 | 131 | 1,027 | 1,229 |
| Hong Kong | 113 | 117 | 950 | 980 |
| France | 104 | 105 | 2,998 | 2,995 |
| Japan | 101 | 101 | 2,120 | 2,112 |
| Sweden | 100 | 100 | 1,095 | 1,093 |
| Switzerland | 89 | 89 | 1,173 | 1,164 |
| Germany | 87 | 87 | 2,169 | 2,175 |
| Australia | 63 | 64 | 1,037 | 1,050 |
| Norway | 63 | 63 | 894 | 897 |
| Italy | 54 | 54 | 1,216 | 1,212 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 514 |
| Korea | 33 | 33 | 635 | 630 |
| Netherlands | 26 | 26 | 214 | 213 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## india: PROMOTED

Files: india.json (15267 rows/entries, md5 571934b1)


Candidate: master 46,005 bonds / 3,718 companies (control 46,003 bonds / 3,717 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,718; losses 5260 {'dual_line': 98, 'dropped:missing': 3670, 'matured': 36, 'merged_twin': 1388, 'moved': 10, 'capped': 54, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 30,930, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,561 | 22,116 | 20,841 |
| China | 448 | 441 | 1,971 | 1,933 |
| India | 205 | 206 | 2,363 | 2,365 |
| UK | 130 | 132 | 1,814 | 1,811 |
| Canada | 131 | 131 | 1,027 | 1,105 |
| Hong Kong | 113 | 117 | 950 | 980 |
| France | 104 | 105 | 2,998 | 2,995 |
| Japan | 101 | 101 | 2,120 | 2,119 |
| Sweden | 100 | 100 | 1,095 | 1,093 |
| Switzerland | 89 | 89 | 1,173 | 1,164 |
| Germany | 87 | 87 | 2,169 | 2,175 |
| Australia | 63 | 64 | 1,037 | 1,050 |
| Norway | 63 | 63 | 894 | 897 |
| Italy | 54 | 54 | 1,216 | 1,212 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 514 |
| Korea | 33 | 33 | 635 | 630 |
| Netherlands | 26 | 26 | 214 | 213 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## hongkong: PROMOTED

Files: hongkong.json (1316 rows/entries, md5 1fbb6653)


Candidate: master 46,005 bonds / 3,718 companies (control 46,005 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,718; losses 5260 {'dual_line': 98, 'dropped:missing': 3670, 'matured': 36, 'merged_twin': 1388, 'moved': 10, 'capped': 54, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 30,930, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,561 | 22,116 | 20,841 |
| China | 448 | 441 | 1,971 | 1,933 |
| India | 205 | 206 | 2,363 | 2,365 |
| UK | 130 | 132 | 1,814 | 1,811 |
| Canada | 131 | 131 | 1,027 | 1,105 |
| Hong Kong | 113 | 117 | 950 | 980 |
| France | 104 | 105 | 2,998 | 2,995 |
| Japan | 101 | 101 | 2,120 | 2,119 |
| Sweden | 100 | 100 | 1,095 | 1,093 |
| Switzerland | 89 | 89 | 1,173 | 1,164 |
| Germany | 87 | 87 | 2,169 | 2,175 |
| Australia | 63 | 64 | 1,037 | 1,050 |
| Norway | 63 | 63 | 894 | 897 |
| Italy | 54 | 54 | 1,216 | 1,212 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 514 |
| Korea | 33 | 33 | 635 | 630 |
| Netherlands | 26 | 26 | 214 | 213 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## japan: PROMOTED

Files: japan.json (72 rows/entries, md5 42e2ece2)


Candidate: master 46,005 bonds / 3,718 companies (control 46,005 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,718; losses 5260 {'dual_line': 98, 'dropped:missing': 3670, 'matured': 36, 'merged_twin': 1388, 'moved': 10, 'capped': 54, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 30,930, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,561 | 22,116 | 20,841 |
| China | 448 | 441 | 1,971 | 1,933 |
| India | 205 | 206 | 2,363 | 2,365 |
| UK | 130 | 132 | 1,814 | 1,811 |
| Canada | 131 | 131 | 1,027 | 1,105 |
| Hong Kong | 113 | 117 | 950 | 980 |
| France | 104 | 105 | 2,998 | 2,995 |
| Japan | 101 | 101 | 2,120 | 2,119 |
| Sweden | 100 | 100 | 1,095 | 1,093 |
| Switzerland | 89 | 89 | 1,173 | 1,164 |
| Germany | 87 | 87 | 2,169 | 2,175 |
| Australia | 63 | 64 | 1,037 | 1,050 |
| Norway | 63 | 63 | 894 | 897 |
| Italy | 54 | 54 | 1,216 | 1,212 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 514 |
| Korea | 33 | 33 | 635 | 630 |
| Netherlands | 26 | 26 | 214 | 213 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## singapore: PROMOTED

Files: singapore.json (15 rows/entries, md5 e396fc13)


Candidate: master 46,005 bonds / 3,718 companies (control 46,005 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,718; losses 5260 {'dual_line': 98, 'dropped:missing': 3670, 'matured': 36, 'merged_twin': 1388, 'moved': 10, 'capped': 54, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 30,930, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,561 | 22,116 | 20,841 |
| China | 448 | 441 | 1,971 | 1,933 |
| India | 205 | 206 | 2,363 | 2,365 |
| UK | 130 | 132 | 1,814 | 1,811 |
| Canada | 131 | 131 | 1,027 | 1,105 |
| Hong Kong | 113 | 117 | 950 | 980 |
| France | 104 | 105 | 2,998 | 2,995 |
| Japan | 101 | 101 | 2,120 | 2,119 |
| Sweden | 100 | 100 | 1,095 | 1,093 |
| Switzerland | 89 | 89 | 1,173 | 1,164 |
| Germany | 87 | 87 | 2,169 | 2,175 |
| Australia | 63 | 64 | 1,037 | 1,050 |
| Norway | 63 | 63 | 894 | 897 |
| Italy | 54 | 54 | 1,216 | 1,212 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 514 |
| Korea | 33 | 33 | 635 | 630 |
| Netherlands | 26 | 26 | 214 | 213 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53845 rows/entries, md5 cc2bcab5), ibkr_giants.json (259013 rows/entries, md5 817906b5)

- gate: 5 unexplained losses vs the live pack

Candidate: master 46,131 bonds / 3,720 companies (control 46,005 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 5471 {'dual_line': 73, 'dropped:missing': 3670, 'matured': 36, 'merged_twin': 1466, 'capped': 207, 'moved': 15, 'dropped:under_usd50m': 1, 'listed_child': 3}; FIRDS bonds 30,903, attribution errors 0 (control 0).

### New unexplained losses (5)

- 005490.KS `US73730EAE32` 5.875% 17-JAN-2033: **moved** -> PKX (tv_family)
- 015760.KS `US50064YAS28` 5% 18-JUL-2028: **moved** -> KEP (tv_family)
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,562 | 22,116 | 20,893 |
| China | 448 | 441 | 1,971 | 1,961 |
| Taiwan | 235 | 235 | 1,336 | 1,338 |
| India | 205 | 206 | 2,363 | 2,365 |
| UK | 130 | 132 | 1,814 | 1,818 |
| Canada | 131 | 131 | 1,027 | 1,100 |
| Hong Kong | 113 | 118 | 950 | 958 |
| France | 104 | 105 | 2,998 | 2,998 |
| Japan | 101 | 101 | 2,120 | 2,134 |
| Sweden | 100 | 100 | 1,095 | 1,094 |
| Switzerland | 89 | 89 | 1,173 | 1,170 |
| Germany | 87 | 87 | 2,169 | 2,178 |
| Australia | 63 | 64 | 1,037 | 1,052 |
| Norway | 63 | 63 | 894 | 901 |
| Italy | 54 | 54 | 1,216 | 1,212 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 542 |
| Korea | 33 | 33 | 635 | 633 |
| Netherlands | 26 | 26 | 214 | 213 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 87->84; HSBA.L 242->241; SIE.DE 45->45; AVB 15->15; EQR 14->13; 600036.SS 6->6; ROL 1->1

