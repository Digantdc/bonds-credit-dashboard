# Bond-source promotion 2026-10-23 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 31d99ba7, 3718 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,294 bonds, pack rows 3,675, losses {'dropped:missing': 16971, 'matured': 55, 'dual_line': 347, 'capped': 32, 'merged_twin': 3, 'moved': 33}, unexplained 17004, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41740 rows/entries, md5 df007dee), lei/company_lei.json (7800 rows/entries, md5 dd580d14), lei/group_leis.json (7365 rows/entries, md5 b1d8519f), lei/group_listed_children.json (2 rows/entries, md5 3bc6323c)

- gate: 4 unexplained losses vs the live pack

Candidate: master 45,325 bonds / 3,678 companies (control 45,294 bonds / 3,675 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,678; losses 17447 {'dropped:missing': 16974, 'matured': 55, 'dual_line': 346, 'capped': 32, 'merged_twin': 6, 'moved': 34}; FIRDS bonds 31,052, attribution errors 0 (control 0).

### New unexplained losses (4)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- LAC.TO `US53680QAA67` 1.75% 15-JAN-2027: **moved** -> LAR.TO (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,514 | 22,978 | 19,576 |
| China | 454 | 450 | 1,980 | 1,959 |
| Taiwan | 236 | 237 | 1,352 | 1,422 |
| India | 204 | 205 | 2,405 | 2,446 |
| Canada | 135 | 133 | 1,050 | 902 |
| UK | 131 | 127 | 1,810 | 1,890 |
| Hong Kong | 111 | 116 | 977 | 1,150 |
| France | 104 | 103 | 3,003 | 2,983 |
| Japan | 101 | 102 | 2,124 | 2,291 |
| Sweden | 99 | 99 | 1,099 | 1,088 |
| Switzerland | 89 | 89 | 1,017 | 1,200 |
| Germany | 87 | 87 | 2,188 | 2,113 |
| Australia | 64 | 63 | 1,052 | 963 |
| Italy | 54 | 54 | 1,227 | 1,222 |
| Singapore | 48 | 48 | 306 | 294 |
| Spain | 41 | 44 | 517 | 641 |
| Finland | 31 | 31 | 438 | 437 |
| Poland | 28 | 28 | 140 | 138 |
| Netherlands | 26 | 26 | 214 | 386 |
| Denmark | 25 | 25 | 693 | 682 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->86; BMW.DE 93->69; HSBA.L 242->238; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3682 rows/entries, md5 4e080ab9)

- gate: 2 unexplained losses vs the live pack

Candidate: master 45,298 bonds / 3,676 companies (control 45,294 bonds / 3,675 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,676; losses 17455 {'dropped:missing': 16973, 'matured': 54, 'capped': 34, 'dual_line': 358, 'merged_twin': 3, 'moved': 33}; FIRDS bonds 31,016, attribution errors 0 (control 0).

### New unexplained losses (2)

- 2891.TW `TW000F012CK3` 9% 21-OCT-2026: **dropped:missing**
- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,511 | 22,978 | 19,232 |
| China | 454 | 449 | 1,980 | 1,957 |
| Taiwan | 236 | 237 | 1,352 | 1,426 |
| India | 204 | 205 | 2,405 | 2,446 |
| Canada | 135 | 134 | 1,050 | 1,229 |
| UK | 131 | 128 | 1,810 | 2,045 |
| Hong Kong | 111 | 116 | 977 | 989 |
| France | 104 | 103 | 3,003 | 2,985 |
| Japan | 101 | 102 | 2,124 | 2,290 |
| Sweden | 99 | 99 | 1,099 | 1,089 |
| Switzerland | 89 | 89 | 1,017 | 1,198 |
| Germany | 87 | 87 | 2,188 | 2,109 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 963 |
| Italy | 54 | 54 | 1,227 | 1,221 |
| Singapore | 48 | 48 | 306 | 293 |
| Spain | 41 | 44 | 517 | 641 |
| Korea | 33 | 33 | 642 | 641 |
| Finland | 31 | 31 | 438 | 437 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 386 |
| Denmark | 25 | 25 | 693 | 681 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->85; BMW.DE 93->69; HSBA.L 242->238; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53602 rows/entries, md5 0823816e), ibkr_giants.json (262072 rows/entries, md5 d3a63fbf)

- gate: 35 unexplained losses vs the live pack

Candidate: master 45,338 bonds / 3,678 companies (control 45,294 bonds / 3,675 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,678; losses 17583 {'dropped:missing': 16984, 'capped': 101, 'merged_twin': 26, 'moved': 55, 'matured': 42, 'dual_line': 375}; FIRDS bonds 30,995, attribution errors 0 (control 0).

### New unexplained losses (35)

- 0012.HK `XS0693971235` 5.2% 20-OCT-2026: **dropped:missing**
- 015760.KS `XS3219365635` 4% 04-MAY-2031: **moved** -> KEP (ibkr_family)
- 0883.HK `CND1000BFVJ9` 1.37% 21-OCT-2026: **dropped:missing**
- 1171.HK `CND1000BB9C2` 1.39% 21-OCT-2026: **dropped:missing**
- 1788.HK `XS3213413571` 3.91% 20-OCT-2026: **dropped:missing**
- 2588.HK `XS2625985515` 4.5% 23-MAY-2028: **moved** -> 1359.HK (ibkr_family:firds_disagrees)
- 2588.HK `US66980Q2D87` 5.75% 09-NOV-2028: **moved** -> 1359.HK (ibkr_family:firds_disagrees)
- 7532.T `JP363965AMA4` 0.13% 21-OCT-2026: **dropped:missing**
- AVB `US26884ABE29` 4.5% 01-JUN-2045: **moved** -> EQR (ibkr_family)
- AVB `US26884ABH59` 4% 01-AUG-2047: **moved** -> EQR (ibkr_family)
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
- DKL `US24665FAG72` 6.875% 01-JUN-2034: **moved** -> DK (ibkr_family:firds_disagrees)
- ENTRA.OL `NO0013753269` 5% 22-OCT-2026: **dropped:missing**
- HIFS `US433323PB29` 3.6% 21-OCT-2026: **dropped:missing**
- HIFS `US433323PG16` 3.7% 21-OCT-2026: **dropped:missing**
- HIFS `US433323PM83` 3.55% 22-OCT-2026: **dropped:missing**
- NBN `US66405SGG93` 3.85% 22-OCT-2026: **dropped:missing**
- OXY `US674599DU67` 7.95% 15-APR-2029: **moved** -> APC (ibkr_family:firds_disagrees)
- OXY `US674599DX07` 7.5% 01-NOV-2096: **moved** -> APC (ibkr_family:firds_disagrees)
- PEO.WA `PLO234801168` 0% 22-OCT-2026: **dropped:missing**
- SHG `KR60555539A0` 1.756% 22-OCT-2026: **dropped:missing**
- XP `XS3359681239` 4.2% 20-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,515 | 22,978 | 19,623 |
| China | 454 | 449 | 1,980 | 1,981 |
| Taiwan | 236 | 237 | 1,352 | 1,422 |
| India | 204 | 205 | 2,405 | 2,444 |
| Canada | 135 | 132 | 1,050 | 883 |
| UK | 131 | 127 | 1,810 | 1,887 |
| Hong Kong | 111 | 117 | 977 | 1,121 |
| France | 104 | 103 | 3,003 | 2,988 |
| Japan | 101 | 102 | 2,124 | 2,287 |
| Sweden | 99 | 99 | 1,099 | 1,089 |
| Switzerland | 89 | 89 | 1,017 | 1,199 |
| Germany | 87 | 87 | 2,188 | 2,109 |
| Norway | 64 | 64 | 900 | 901 |
| Australia | 64 | 63 | 1,052 | 964 |
| Italy | 54 | 54 | 1,227 | 1,222 |
| Singapore | 48 | 48 | 306 | 293 |
| Spain | 41 | 44 | 517 | 641 |
| Korea | 33 | 33 | 642 | 640 |
| Finland | 31 | 31 | 438 | 437 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 387 |
| Denmark | 25 | 25 | 693 | 681 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->115; 7203.T 99->85; BMW.DE 93->69; HSBA.L 242->238; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

