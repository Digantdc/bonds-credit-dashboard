# Bond-source promotion 2026-10-24 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 31d99ba7, 3718 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,281 bonds, pack rows 3,675, losses {'dropped:missing': 16971, 'matured': 62, 'dual_line': 400, 'capped': 32, 'merged_twin': 3, 'moved': 6, 'dropped:under_usd50m': 1}, unexplained 16978, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41740 rows/entries, md5 df007dee), lei/company_lei.json (7800 rows/entries, md5 dd580d14), lei/group_leis.json (7365 rows/entries, md5 b1d8519f), lei/group_listed_children.json (2 rows/entries, md5 3bc6323c)

- gate: 4 unexplained losses vs the live pack

Candidate: master 45,312 bonds / 3,678 companies (control 45,281 bonds / 3,675 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,678; losses 17481 {'dropped:missing': 16974, 'matured': 62, 'dual_line': 399, 'capped': 32, 'merged_twin': 6, 'moved': 7, 'dropped:under_usd50m': 1}; FIRDS bonds 31,045, attribution errors 0 (control 0).

### New unexplained losses (4)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- LAC.TO `US53680QAA67` 1.75% 15-JAN-2027: **moved** -> LAR (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,515 | 22,978 | 19,468 |
| China | 454 | 450 | 1,980 | 1,957 |
| Taiwan | 236 | 237 | 1,352 | 1,422 |
| India | 204 | 205 | 2,405 | 2,443 |
| Canada | 135 | 134 | 1,050 | 1,012 |
| UK | 131 | 127 | 1,810 | 1,890 |
| Hong Kong | 111 | 116 | 977 | 1,150 |
| France | 104 | 103 | 3,003 | 2,979 |
| Japan | 101 | 102 | 2,124 | 2,291 |
| Sweden | 99 | 99 | 1,099 | 1,088 |
| Switzerland | 89 | 89 | 1,017 | 1,200 |
| Germany | 87 | 87 | 2,188 | 2,112 |
| Norway | 64 | 63 | 900 | 899 |
| Australia | 64 | 62 | 1,052 | 962 |
| Italy | 54 | 54 | 1,227 | 1,219 |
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

Candidate: master 45,285 bonds / 3,676 companies (control 45,281 bonds / 3,675 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,676; losses 17489 {'dropped:missing': 16973, 'matured': 61, 'capped': 34, 'dual_line': 411, 'merged_twin': 3, 'moved': 6, 'dropped:under_usd50m': 1}; FIRDS bonds 31,009, attribution errors 0 (control 0).

### New unexplained losses (2)

- 2891.TW `TW000F012CK3` 9% 21-OCT-2026: **dropped:missing**
- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,511 | 22,978 | 19,124 |
| China | 454 | 449 | 1,980 | 1,955 |
| Taiwan | 236 | 237 | 1,352 | 1,426 |
| India | 204 | 205 | 2,405 | 2,443 |
| Canada | 135 | 136 | 1,050 | 1,339 |
| UK | 131 | 128 | 1,810 | 2,045 |
| Hong Kong | 111 | 116 | 977 | 989 |
| France | 104 | 103 | 3,003 | 2,981 |
| Japan | 101 | 102 | 2,124 | 2,290 |
| Sweden | 99 | 99 | 1,099 | 1,089 |
| Switzerland | 89 | 89 | 1,017 | 1,198 |
| Germany | 87 | 87 | 2,188 | 2,108 |
| Norway | 64 | 63 | 900 | 900 |
| Australia | 64 | 62 | 1,052 | 962 |
| Italy | 54 | 54 | 1,227 | 1,218 |
| Singapore | 48 | 48 | 306 | 293 |
| Spain | 41 | 44 | 517 | 641 |
| Korea | 33 | 33 | 642 | 641 |
| Finland | 31 | 31 | 438 | 437 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 386 |
| Denmark | 25 | 25 | 693 | 681 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->85; BMW.DE 93->69; HSBA.L 242->238; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53538 rows/entries, md5 42257437), ibkr_giants.json (261320 rows/entries, md5 aae6e38c)

- gate: 19 unexplained losses vs the live pack

Candidate: master 45,260 bonds / 3,675 companies (control 45,281 bonds / 3,675 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,675; losses 17683 {'dropped:missing': 16990, 'merged_twin': 85, 'capped': 158, 'matured': 43, 'dual_line': 400, 'moved': 6, 'dropped:under_usd50m': 1}; FIRDS bonds 30,988, attribution errors 0 (control 0).

### New unexplained losses (19)

- 0012.HK `XS0693971235` 5.2% 20-OCT-2026: **dropped:missing**
- 030200.KS `KR609523AEA6` 5.095% 23-OCT-2026: **dropped:missing**
- 0883.HK `CND1000BFVJ9` 1.37% 21-OCT-2026: **dropped:missing**
- 1171.HK `CND1000BB9C2` 1.39% 21-OCT-2026: **dropped:missing**
- 1788.HK `XS3213413571` 3.91% 20-OCT-2026: **dropped:missing**
- 1788.HK `XS3355357156` 1.7% 23-OCT-2026: **dropped:missing**
- 7532.T `JP363965AMA4` 0.13% 21-OCT-2026: **dropped:missing**
- ENTRA.OL `NO0013753269` 5% 22-OCT-2026: **dropped:missing**
- HIFS `US433323PB29` 3.6% 21-OCT-2026: **dropped:missing**
- HIFS `US433323PG16` 3.7% 21-OCT-2026: **dropped:missing**
- HIFS `US433323PM83` 3.55% 22-OCT-2026: **dropped:missing**
- HIFS `US433323PZ96` 3.8% 23-OCT-2026: **dropped:missing**
- NBN `US66405SGC89` 3.5% 23-OCT-2026: **dropped:missing**
- NBN `US66405SGH76` 3.9% 23-OCT-2026: **dropped:missing**
- NBN `US66405SGG93` 3.85% 22-OCT-2026: **dropped:missing**
- PEO.WA `PLO234801168` 0% 22-OCT-2026: **dropped:missing**
- SGKN.SW `CH1525111733` 0.1% 23-OCT-2026: **dropped:missing**
- SHG `KR60555539A0` 1.756% 22-OCT-2026: **dropped:missing**
- XP `XS3359681239` 4.2% 20-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,513 | 22,978 | 19,438 |
| China | 454 | 449 | 1,980 | 1,955 |
| Taiwan | 236 | 237 | 1,352 | 1,422 |
| India | 204 | 205 | 2,405 | 2,443 |
| Canada | 135 | 134 | 1,050 | 1,007 |
| UK | 131 | 127 | 1,810 | 1,888 |
| Hong Kong | 111 | 116 | 977 | 1,143 |
| France | 104 | 103 | 3,003 | 2,981 |
| Japan | 101 | 102 | 2,124 | 2,290 |
| Sweden | 99 | 99 | 1,099 | 1,089 |
| Switzerland | 89 | 89 | 1,017 | 1,198 |
| Germany | 87 | 87 | 2,188 | 2,108 |
| Norway | 64 | 63 | 900 | 900 |
| Australia | 64 | 62 | 1,052 | 962 |
| Italy | 54 | 54 | 1,227 | 1,218 |
| Singapore | 48 | 48 | 306 | 293 |
| Spain | 41 | 44 | 517 | 641 |
| Korea | 33 | 33 | 642 | 641 |
| Finland | 31 | 31 | 438 | 437 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 386 |
| Denmark | 25 | 25 | 693 | 681 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->115; 7203.T 99->85; BMW.DE 93->69; HSBA.L 242->238; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

