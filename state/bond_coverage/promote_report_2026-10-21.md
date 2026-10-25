# Bond-source promotion 2026-10-21 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 31d99ba7, 3718 rows; web_public equal: False). Control (the sources live before this run, no candidate): 47,603 bonds, pack rows 3,721, losses {'dropped:missing': 1612, 'matured': 28, 'merged_twin': 239, 'moved': 11, 'dual_line': 81, 'capped': 11, 'listed_child': 1}, unexplained 1623, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41740 rows/entries, md5 df007dee), lei/company_lei.json (7800 rows/entries, md5 dd580d14), lei/group_leis.json (7365 rows/entries, md5 b1d8519f), lei/group_listed_children.json (2 rows/entries, md5 3bc6323c)

- gate: 4 unexplained losses vs the live pack

Candidate: master 47,615 bonds / 3,722 companies (control 47,603 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,722; losses 1990 {'dropped:missing': 1615, 'matured': 28, 'merged_twin': 243, 'moved': 12, 'dual_line': 81, 'capped': 10, 'listed_child': 1}; FIRDS bonds 31,079, attribution errors 0 (control 0).

### New unexplained losses (4)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- LAC.TO `US53680QAA67` 1.75% 15-JAN-2027: **moved** -> LAR.TO (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,553 | 22,978 | 22,368 |
| China | 454 | 453 | 1,980 | 2,001 |
| Taiwan | 236 | 236 | 1,352 | 1,348 |
| India | 204 | 203 | 2,405 | 2,377 |
| Canada | 135 | 140 | 1,050 | 1,050 |
| UK | 131 | 130 | 1,810 | 1,815 |
| Hong Kong | 111 | 112 | 977 | 955 |
| France | 104 | 104 | 3,003 | 2,997 |
| Japan | 101 | 101 | 2,124 | 2,128 |
| Sweden | 99 | 100 | 1,099 | 1,094 |
| Switzerland | 89 | 89 | 1,017 | 1,184 |
| Germany | 87 | 88 | 2,188 | 2,180 |
| Norway | 64 | 64 | 900 | 899 |
| Australia | 64 | 63 | 1,052 | 1,044 |
| Italy | 54 | 54 | 1,227 | 1,226 |
| Singapore | 48 | 48 | 306 | 307 |
| Korea | 33 | 33 | 642 | 640 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->86; HSBA.L 242->242; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3682 rows/entries, md5 4e080ab9)

- gate: 2 unexplained losses vs the live pack

Candidate: master 47,607 bonds / 3,721 companies (control 47,603 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,721; losses 2020 {'dropped:missing': 1614, 'matured': 27, 'merged_twin': 239, 'moved': 11, 'dual_line': 115, 'capped': 13, 'listed_child': 1}; FIRDS bonds 31,042, attribution errors 0 (control 0).

### New unexplained losses (2)

- 2891.TW `TW000F012CK3` 9% 21-OCT-2026: **dropped:missing**
- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,553 | 22,978 | 22,222 |
| China | 454 | 452 | 1,980 | 1,999 |
| India | 204 | 203 | 2,405 | 2,377 |
| Canada | 135 | 140 | 1,050 | 1,189 |
| UK | 131 | 130 | 1,810 | 1,816 |
| Hong Kong | 111 | 112 | 977 | 953 |
| France | 104 | 104 | 3,003 | 2,999 |
| Japan | 101 | 101 | 2,124 | 2,128 |
| Sweden | 99 | 100 | 1,099 | 1,095 |
| Switzerland | 89 | 89 | 1,017 | 1,182 |
| Germany | 87 | 88 | 2,188 | 2,177 |
| Australia | 64 | 63 | 1,052 | 1,044 |
| Italy | 54 | 54 | 1,227 | 1,226 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->86; HSBA.L 242->242; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53733 rows/entries, md5 e583a15a), ibkr_giants.json (263593 rows/entries, md5 463a8373)

- gate: 20 unexplained losses vs the live pack

Candidate: master 47,597 bonds / 3,720 companies (control 47,603 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 2039 {'dropped:missing': 1615, 'merged_twin': 268, 'moved': 28, 'matured': 25, 'dual_line': 81, 'capped': 21, 'listed_child': 1}; FIRDS bonds 31,016, attribution errors 0 (control 0).

### New unexplained losses (20)

- 0012.HK `XS0693971235` 5.2% 20-OCT-2026: **dropped:missing**
- 1788.HK `XS3213413571` 3.91% 20-OCT-2026: **dropped:missing**
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- BN.TO `CA37252BAD43` 2.955% 01-MAR-2027: **moved** -> BN (lei_group)
- BN.TO `CA11257ZAF68` 3.8% 16-MAR-2027: **moved** -> BN (ibkr_family)
- BN.TO `US11284DAC92` 4.5% 01-APR-2027: **moved** -> BN (lei_group)
- BN.TO `US69867DAC20` 8.5% 15-MAY-2027: **moved** -> BN (lei_group)
- BN.TO `US18060TAC99` 6.75% 15-MAY-2028: **moved** -> BN (lei_group)
- BN.TO `CA786688AE17` 5.909% 19-MAY-2028: **moved** -> BN (lei_group)
- BN.TO `US18060TAD72` 6.75% 15-FEB-2030: **moved** -> BN (lei_group)
- BN.TO `CA786688AA94` 3.261% 05-MAR-2031: **moved** -> BN (lei_group)
- BN.TO `US66679NAB64` 6.75% 15-JUL-2032: **moved** -> BN (lei_group)
- BN.TO `USC6681NAB58` 6.75% 15-JUL-2032: **moved** -> BN (lei_group)
- BN.TO `US18060TAE55` 6.75% 15-SEP-2032: **moved** -> BN (lei_group)
- BN.TO `CA10549PAJ09` 5.95% 14-JUN-2035: **moved** -> BN (ibkr_family)
- BN.TO `US11271L1026` 4.625% 16-OCT-2080: **moved** -> BN (lei_group)
- BN.TO `CA786688AC50` 4.95% 24-MAR-2081: **moved** -> BN (lei_group)
- XP `XS3359681239` 4.2% 20-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,553 | 22,978 | 22,376 |
| China | 454 | 452 | 1,980 | 1,999 |
| Taiwan | 236 | 236 | 1,352 | 1,348 |
| India | 204 | 203 | 2,405 | 2,377 |
| Canada | 135 | 139 | 1,050 | 1,032 |
| UK | 131 | 130 | 1,810 | 1,816 |
| Hong Kong | 111 | 112 | 977 | 950 |
| France | 104 | 104 | 3,003 | 2,999 |
| Japan | 101 | 101 | 2,124 | 2,128 |
| Sweden | 99 | 100 | 1,099 | 1,095 |
| Switzerland | 89 | 89 | 1,017 | 1,182 |
| Germany | 87 | 88 | 2,188 | 2,177 |
| Australia | 64 | 63 | 1,052 | 1,044 |
| Italy | 54 | 54 | 1,227 | 1,226 |
| Korea | 33 | 33 | 642 | 639 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->86; HSBA.L 242->242; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

