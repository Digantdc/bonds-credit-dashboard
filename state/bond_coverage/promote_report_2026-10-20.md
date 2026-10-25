# Bond-source promotion 2026-10-20 - firds: HELD, taiwan: HELD, india: PROMOTED, hongkong: PROMOTED, japan: PROMOTED, singapore: PROMOTED

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 31d99ba7, 3718 rows; web_public equal: True). Control (the sources live before this run, no candidate): 47,686 bonds, pack rows 3,720, losses {'dropped:missing': 1261, 'matured': 18, 'moved': 33, 'merged_twin': 146, 'capped': 6, 'dual_line': 23}, unexplained 1294, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41740 rows/entries, md5 df007dee), lei/company_lei.json (7800 rows/entries, md5 dd580d14), lei/group_leis.json (7365 rows/entries, md5 b1d8519f), lei/group_listed_children.json (2 rows/entries, md5 3bc6323c)

- gate: 4 unexplained losses vs the live pack

Candidate: master 47,702 bonds / 3,722 companies (control 47,686 bonds / 3,720 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,722; losses 1495 {'dropped:missing': 1264, 'matured': 18, 'moved': 34, 'merged_twin': 150, 'capped': 6, 'dual_line': 23}; FIRDS bonds 31,092, attribution errors 0 (control 0).

### New unexplained losses (4)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- LAC.TO `US53680QAA67` 1.75% 15-JAN-2027: **moved** -> LAR.TO (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,551 | 22,978 | 22,426 |
| China | 454 | 453 | 1,980 | 1,976 |
| Taiwan | 236 | 236 | 1,352 | 1,351 |
| India | 204 | 204 | 2,405 | 2,400 |
| Canada | 135 | 138 | 1,050 | 1,033 |
| UK | 131 | 131 | 1,810 | 1,815 |
| Hong Kong | 111 | 114 | 977 | 985 |
| France | 104 | 104 | 3,003 | 3,000 |
| Japan | 101 | 101 | 2,124 | 2,130 |
| Sweden | 99 | 100 | 1,099 | 1,095 |
| Switzerland | 89 | 89 | 1,017 | 1,183 |
| Germany | 87 | 88 | 2,188 | 2,185 |
| Australia | 64 | 63 | 1,052 | 1,046 |
| Singapore | 48 | 48 | 306 | 308 |
| Korea | 33 | 33 | 642 | 640 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->90; HSBA.L 242->242; SIE.DE 45->45; AVB 17->16; EQR 12->13; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3682 rows/entries, md5 4e080ab9)

- gate: 2 unexplained losses vs the live pack

Candidate: master 47,689 bonds / 3,720 companies (control 47,686 bonds / 3,720 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 1525 {'dropped:missing': 1263, 'matured': 18, 'moved': 33, 'merged_twin': 146, 'capped': 8, 'dual_line': 57}; FIRDS bonds 31,055, attribution errors 0 (control 0).

### New unexplained losses (2)

- 2891.TW `TW000F012CK3` 9% 21-OCT-2026: **dropped:missing**
- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,550 | 22,978 | 22,280 |
| China | 454 | 452 | 1,980 | 1,974 |
| Taiwan | 236 | 236 | 1,352 | 1,354 |
| India | 204 | 204 | 2,405 | 2,400 |
| Canada | 135 | 138 | 1,050 | 1,170 |
| UK | 131 | 131 | 1,810 | 1,816 |
| Hong Kong | 111 | 114 | 977 | 983 |
| France | 104 | 104 | 3,003 | 3,002 |
| Japan | 101 | 101 | 2,124 | 2,130 |
| Sweden | 99 | 100 | 1,099 | 1,096 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,181 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 1,046 |
| Singapore | 48 | 48 | 306 | 307 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->90; HSBA.L 242->242; SIE.DE 45->45; AVB 17->16; EQR 12->13; 600036.SS 6->6; ROL 1->1

## india: PROMOTED

Files: india.json (15413 rows/entries, md5 b415a115)


Candidate: master 47,686 bonds / 3,720 companies (control 47,686 bonds / 3,720 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 1487 {'dropped:missing': 1261, 'matured': 18, 'moved': 33, 'merged_twin': 146, 'capped': 6, 'dual_line': 23}; FIRDS bonds 31,055, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,550 | 22,978 | 22,416 |
| China | 454 | 452 | 1,980 | 1,974 |
| Taiwan | 236 | 236 | 1,352 | 1,351 |
| India | 204 | 204 | 2,405 | 2,400 |
| Canada | 135 | 138 | 1,050 | 1,034 |
| UK | 131 | 131 | 1,810 | 1,816 |
| Hong Kong | 111 | 114 | 977 | 983 |
| France | 104 | 104 | 3,003 | 3,002 |
| Japan | 101 | 101 | 2,124 | 2,130 |
| Sweden | 99 | 100 | 1,099 | 1,096 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,181 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 1,046 |
| Singapore | 48 | 48 | 306 | 307 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->90; HSBA.L 242->242; SIE.DE 45->45; AVB 17->16; EQR 12->13; 600036.SS 6->6; ROL 1->1

## hongkong: PROMOTED

Files: hongkong.json (1310 rows/entries, md5 11ebce25)


Candidate: master 47,686 bonds / 3,720 companies (control 47,686 bonds / 3,720 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 1487 {'dropped:missing': 1261, 'matured': 18, 'moved': 33, 'merged_twin': 146, 'capped': 6, 'dual_line': 23}; FIRDS bonds 31,055, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,550 | 22,978 | 22,416 |
| China | 454 | 452 | 1,980 | 1,974 |
| Taiwan | 236 | 236 | 1,352 | 1,351 |
| India | 204 | 204 | 2,405 | 2,400 |
| Canada | 135 | 138 | 1,050 | 1,034 |
| UK | 131 | 131 | 1,810 | 1,816 |
| Hong Kong | 111 | 114 | 977 | 983 |
| France | 104 | 104 | 3,003 | 3,002 |
| Japan | 101 | 101 | 2,124 | 2,130 |
| Sweden | 99 | 100 | 1,099 | 1,096 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,181 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 1,046 |
| Singapore | 48 | 48 | 306 | 307 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->90; HSBA.L 242->242; SIE.DE 45->45; AVB 17->16; EQR 12->13; 600036.SS 6->6; ROL 1->1

## japan: PROMOTED

Files: japan.json (72 rows/entries, md5 59d0c4da)


Candidate: master 47,686 bonds / 3,720 companies (control 47,686 bonds / 3,720 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 1487 {'dropped:missing': 1261, 'matured': 18, 'moved': 33, 'merged_twin': 146, 'capped': 6, 'dual_line': 23}; FIRDS bonds 31,055, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,550 | 22,978 | 22,416 |
| China | 454 | 452 | 1,980 | 1,974 |
| Taiwan | 236 | 236 | 1,352 | 1,351 |
| India | 204 | 204 | 2,405 | 2,400 |
| Canada | 135 | 138 | 1,050 | 1,034 |
| UK | 131 | 131 | 1,810 | 1,816 |
| Hong Kong | 111 | 114 | 977 | 983 |
| France | 104 | 104 | 3,003 | 3,002 |
| Japan | 101 | 101 | 2,124 | 2,130 |
| Sweden | 99 | 100 | 1,099 | 1,096 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,181 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 1,046 |
| Singapore | 48 | 48 | 306 | 307 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->90; HSBA.L 242->242; SIE.DE 45->45; AVB 17->16; EQR 12->13; 600036.SS 6->6; ROL 1->1

## singapore: PROMOTED

Files: singapore.json (15 rows/entries, md5 4f7a2903)


Candidate: master 47,686 bonds / 3,720 companies (control 47,686 bonds / 3,720 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 1487 {'dropped:missing': 1261, 'matured': 18, 'moved': 33, 'merged_twin': 146, 'capped': 6, 'dual_line': 23}; FIRDS bonds 31,055, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,550 | 22,978 | 22,416 |
| China | 454 | 452 | 1,980 | 1,974 |
| Taiwan | 236 | 236 | 1,352 | 1,351 |
| India | 204 | 204 | 2,405 | 2,400 |
| Canada | 135 | 138 | 1,050 | 1,034 |
| UK | 131 | 131 | 1,810 | 1,816 |
| Hong Kong | 111 | 114 | 977 | 983 |
| France | 104 | 104 | 3,003 | 3,002 |
| Japan | 101 | 101 | 2,124 | 2,130 |
| Sweden | 99 | 100 | 1,099 | 1,096 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,181 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 1,046 |
| Singapore | 48 | 48 | 306 | 307 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->90; HSBA.L 242->242; SIE.DE 45->45; AVB 17->16; EQR 12->13; 600036.SS 6->6; ROL 1->1

