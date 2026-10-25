# Bond-source promotion 2026-10-17 - ibkr: PROMOTED

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 e01a7180, 3717 rows; web_public equal: True). Control (the sources live before this run, no candidate): 49,504 bonds, pack rows 3,719, losses {'dropped:missing': 176, 'merged_twin': 344, 'moved': 22, 'matured': 2, 'capped': 45, 'dual_line': 82}, unexplained 198, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## ibkr: PROMOTED

Files: ibkr.json (53847 rows/entries, md5 8129a465), ibkr_giants.json (264617 rows/entries, md5 ad3800f7)


Candidate: master 49,504 bonds / 3,719 companies (control 49,504 bonds / 3,719 rows: the sources as they stood when this unit was judged); pack rows 3,717 (live) -> 3,719; losses 693 {'dropped:missing': 176, 'merged_twin': 344, 'moved': 22, 'capped': 67, 'matured': 2, 'dual_line': 82}; FIRDS bonds 32,403, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,554 | 23,172 | 23,650 |
| China | 449 | 449 | 1,979 | 1,978 |
| India | 205 | 204 | 2,482 | 2,434 |
| Canada | 129 | 134 | 1,103 | 1,110 |
| Hong Kong | 116 | 117 | 1,040 | 1,041 |
| France | 104 | 104 | 3,120 | 3,126 |
| Japan | 101 | 101 | 2,195 | 2,191 |
| Sweden | 100 | 99 | 1,123 | 1,122 |
| Switzerland | 89 | 89 | 1,233 | 1,055 |
| Germany | 87 | 87 | 2,202 | 2,207 |
| Australia | 63 | 64 | 1,139 | 1,144 |
| Norway | 64 | 64 | 906 | 907 |
| Italy | 54 | 54 | 1,260 | 1,259 |
| Spain | 41 | 41 | 540 | 541 |

Spot checks (n_all live -> candidate): CRWV 9->9; F 282->282; SUN 26->26; ET 63->63; 373220.KS 17->17; 051910.KS 17->17; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->93; HSBA.L 243->243; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

