# Bond-source promotion 2026-10-27 - firds: HELD, taiwan: HELD, india: PROMOTED, hongkong: PROMOTED, japan: PROMOTED, singapore: PROMOTED, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 0649de46, 3722 rows; web_public equal: True). Control (the sources live before this run, no candidate): 47,539 bonds, pack rows 3,721, losses {'matured': 39, 'dual_line': 6}, unexplained 0, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 47,649 bonds / 3,726 companies (control 47,539 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,726; losses 62 {'matured': 39, 'capped': 6, 'dual_line': 6, 'merged_twin': 8, 'dropped:missing': 3}; FIRDS bonds 31,105, attribution errors 0 (control 0).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,562 | 22,417 | 22,477 |
| China | 451 | 451 | 1,989 | 1,985 |
| Taiwan | 236 | 236 | 1,343 | 1,342 |
| India | 203 | 203 | 2,372 | 2,366 |
| Canada | 138 | 135 | 1,034 | 1,029 |
| UK | 131 | 133 | 1,815 | 1,822 |
| France | 104 | 104 | 2,999 | 3,006 |
| Japan | 101 | 101 | 2,123 | 2,121 |
| Switzerland | 89 | 89 | 1,180 | 1,181 |
| Germany | 88 | 87 | 2,173 | 2,182 |
| Australia | 63 | 63 | 1,039 | 1,040 |
| Norway | 63 | 63 | 898 | 894 |
| Italy | 54 | 54 | 1,221 | 1,224 |
| Singapore | 48 | 48 | 306 | 305 |
| Korea | 33 | 33 | 640 | 641 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 26 | 26 | 215 | 213 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3694 rows/entries, md5 30599a9a)

- gate: 1 unexplained losses vs the live pack

Candidate: master 47,555 bonds / 3,723 companies (control 47,539 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,723; losses 97 {'matured': 39, 'capped': 8, 'dropped:missing': 1, 'dual_line': 49}; FIRDS bonds 30,999, attribution errors 0 (control 0).

### New unexplained losses (1)

- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,560 | 22,417 | 22,268 |
| China | 451 | 450 | 1,989 | 1,981 |
| Taiwan | 236 | 238 | 1,343 | 1,358 |
| India | 203 | 203 | 2,372 | 2,366 |
| Canada | 138 | 135 | 1,034 | 1,171 |
| Hong Kong | 113 | 113 | 955 | 953 |
| France | 104 | 104 | 2,999 | 2,996 |
| Japan | 101 | 101 | 2,123 | 2,121 |
| Switzerland | 89 | 89 | 1,180 | 1,178 |
| Germany | 88 | 87 | 2,173 | 2,172 |
| Australia | 63 | 63 | 1,039 | 1,037 |
| Norway | 63 | 63 | 898 | 895 |
| Italy | 54 | 54 | 1,221 | 1,219 |
| Singapore | 48 | 48 | 306 | 304 |
| Korea | 33 | 33 | 640 | 639 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## india: PROMOTED

Files: india.json (15362 rows/entries, md5 3749a73c)


Candidate: master 47,543 bonds / 3,724 companies (control 47,539 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,724; losses 45 {'matured': 39, 'dual_line': 6}; FIRDS bonds 30,999, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,560 | 22,417 | 22,411 |
| China | 451 | 450 | 1,989 | 1,981 |
| Taiwan | 236 | 236 | 1,343 | 1,342 |
| India | 203 | 206 | 2,372 | 2,370 |
| Canada | 138 | 135 | 1,034 | 1,028 |
| Hong Kong | 113 | 113 | 955 | 953 |
| France | 104 | 104 | 2,999 | 2,996 |
| Japan | 101 | 101 | 2,123 | 2,121 |
| Switzerland | 89 | 89 | 1,180 | 1,178 |
| Germany | 88 | 87 | 2,173 | 2,172 |
| Australia | 63 | 63 | 1,039 | 1,037 |
| Norway | 63 | 63 | 898 | 895 |
| Italy | 54 | 54 | 1,221 | 1,219 |
| Singapore | 48 | 48 | 306 | 304 |
| Korea | 33 | 33 | 640 | 639 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## hongkong: PROMOTED

Files: hongkong.json (1319 rows/entries, md5 55642a6e)


Candidate: master 47,546 bonds / 3,724 companies (control 47,543 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,724; losses 45 {'matured': 39, 'dual_line': 6}; FIRDS bonds 30,999, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,560 | 22,417 | 22,411 |
| China | 451 | 450 | 1,989 | 1,981 |
| Taiwan | 236 | 236 | 1,343 | 1,342 |
| India | 203 | 206 | 2,372 | 2,370 |
| Canada | 138 | 135 | 1,034 | 1,028 |
| Hong Kong | 113 | 113 | 955 | 956 |
| France | 104 | 104 | 2,999 | 2,996 |
| Japan | 101 | 101 | 2,123 | 2,121 |
| Switzerland | 89 | 89 | 1,180 | 1,178 |
| Germany | 88 | 87 | 2,173 | 2,172 |
| Australia | 63 | 63 | 1,039 | 1,037 |
| Norway | 63 | 63 | 898 | 895 |
| Italy | 54 | 54 | 1,221 | 1,219 |
| Singapore | 48 | 48 | 306 | 304 |
| Korea | 33 | 33 | 640 | 639 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## japan: PROMOTED

Files: japan.json (72 rows/entries, md5 b8337b6e)


Candidate: master 47,546 bonds / 3,724 companies (control 47,546 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,724; losses 45 {'matured': 39, 'dual_line': 6}; FIRDS bonds 30,999, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,560 | 22,417 | 22,411 |
| China | 451 | 450 | 1,989 | 1,981 |
| Taiwan | 236 | 236 | 1,343 | 1,342 |
| India | 203 | 206 | 2,372 | 2,370 |
| Canada | 138 | 135 | 1,034 | 1,028 |
| Hong Kong | 113 | 113 | 955 | 956 |
| France | 104 | 104 | 2,999 | 2,996 |
| Japan | 101 | 101 | 2,123 | 2,121 |
| Switzerland | 89 | 89 | 1,180 | 1,178 |
| Germany | 88 | 87 | 2,173 | 2,172 |
| Australia | 63 | 63 | 1,039 | 1,037 |
| Norway | 63 | 63 | 898 | 895 |
| Italy | 54 | 54 | 1,221 | 1,219 |
| Singapore | 48 | 48 | 306 | 304 |
| Korea | 33 | 33 | 640 | 639 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## singapore: PROMOTED

Files: singapore.json (15 rows/entries, md5 e742bb8d)


Candidate: master 47,546 bonds / 3,724 companies (control 47,546 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,724; losses 45 {'matured': 39, 'dual_line': 6}; FIRDS bonds 30,999, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,560 | 22,417 | 22,411 |
| China | 451 | 450 | 1,989 | 1,981 |
| Taiwan | 236 | 236 | 1,343 | 1,342 |
| India | 203 | 206 | 2,372 | 2,370 |
| Canada | 138 | 135 | 1,034 | 1,028 |
| Hong Kong | 113 | 113 | 955 | 956 |
| France | 104 | 104 | 2,999 | 2,996 |
| Japan | 101 | 101 | 2,123 | 2,121 |
| Switzerland | 89 | 89 | 1,180 | 1,178 |
| Germany | 88 | 87 | 2,173 | 2,172 |
| Australia | 63 | 63 | 1,039 | 1,037 |
| Norway | 63 | 63 | 898 | 895 |
| Italy | 54 | 54 | 1,221 | 1,219 |
| Singapore | 48 | 48 | 306 | 304 |
| Korea | 33 | 33 | 640 | 639 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (54037 rows/entries, md5 5772ae33), ibkr_giants.json (261314 rows/entries, md5 d27b1d8a)

- gate: 5 unexplained losses vs the live pack

Candidate: master 47,648 bonds / 3,723 companies (control 47,546 bonds / 3,724 rows: the sources as they stood when this unit was judged); pack rows 3,722 (live) -> 3,723; losses 306 {'merged_twin': 80, 'capped': 176, 'matured': 39, 'moved': 5, 'dual_line': 6}; FIRDS bonds 30,972, attribution errors 0 (control 0).

### New unexplained losses (5)

- 015760.KS `US50064YAW30` 4.5% 16-JUN-2031: **moved** -> KEP (tv_family)
- 047050.KS `US736918AA16` 5.125% 29-JUN-2031: **moved** -> PKX (tv_family)
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,556 | 1,560 | 22,417 | 22,433 |
| China | 451 | 450 | 1,989 | 1,985 |
| Taiwan | 236 | 236 | 1,343 | 1,344 |
| India | 203 | 206 | 2,372 | 2,370 |
| Canada | 138 | 134 | 1,034 | 1,023 |
| UK | 131 | 131 | 1,815 | 1,822 |
| Hong Kong | 113 | 113 | 955 | 956 |
| France | 104 | 104 | 2,999 | 3,001 |
| Japan | 101 | 101 | 2,123 | 2,138 |
| Sweden | 100 | 100 | 1,095 | 1,096 |
| Switzerland | 89 | 89 | 1,180 | 1,184 |
| Germany | 88 | 87 | 2,173 | 2,176 |
| Norway | 63 | 63 | 898 | 899 |
| Italy | 54 | 54 | 1,221 | 1,219 |
| Singapore | 48 | 48 | 306 | 304 |
| Spain | 41 | 41 | 517 | 545 |
| Korea | 33 | 33 | 640 | 643 |
| Denmark | 25 | 25 | 694 | 695 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 96->95; BMW.DE 87->87; HSBA.L 242->242; SIE.DE 45->45; AVB 15->15; EQR 14->14; 600036.SS 6->6; ROL 1->1

