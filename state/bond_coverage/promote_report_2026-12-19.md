# Bond-source promotion 2026-12-19 - ibkr: PROMOTED

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 c7c39ade, 3693 rows; web_public equal: True). Control (the sources live before this run, no candidate): 47,273 bonds, pack rows 3,730, losses {'capped': 305, 'merged_twin': 89, 'dropped:missing': 40, 'dual_line': 35}, unexplained 40, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## ibkr: PROMOTED

Files: ibkr.json (52516 rows/entries, md5 3fc40380), ibkr_giants.json (231070 rows/entries, md5 ad061094)


Candidate: master 47,274 bonds / 3,728 companies (control 47,273 bonds / 3,730 rows: the sources as they stood when this unit was judged); pack rows 3,693 (live) -> 3,729; losses 481 {'capped': 304, 'merged_twin': 89, 'dual_line': 48, 'dropped:missing': 40}; FIRDS bonds 31,778, attribution errors 0 (control 0).

Named by evidence (bond_qa.explain; rows in promote_qa_2026-12-19.json evidence_rows): {'dual_line': 1}


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,570 | 20,053 | 21,600 |
| China | 431 | 431 | 1,869 | 1,885 |
| Taiwan | 233 | 240 | 1,367 | 1,435 |
| India | 206 | 206 | 2,360 | 2,366 |
| UK | 132 | 136 | 2,106 | 2,202 |
| Canada | 131 | 134 | 1,101 | 1,162 |
| Hong Kong | 115 | 118 | 956 | 1,011 |
| France | 105 | 105 | 2,961 | 3,040 |
| Japan | 99 | 101 | 2,088 | 2,143 |
| Sweden | 97 | 97 | 947 | 1,006 |
| Switzerland | 89 | 89 | 1,140 | 1,175 |
| Germany | 87 | 88 | 2,149 | 2,222 |
| Norway | 62 | 64 | 803 | 888 |
| Australia | 63 | 63 | 1,023 | 1,057 |
| Italy | 53 | 53 | 1,183 | 1,230 |
| Singapore | 48 | 48 | 299 | 300 |
| Spain | 41 | 41 | 509 | 545 |
| Korea | 33 | 34 | 617 | 620 |
| Finland | 31 | 31 | 424 | 430 |
| Poland | 28 | 28 | 129 | 136 |
| Netherlands | 27 | 27 | 218 | 229 |
| Denmark | 25 | 25 | 679 | 707 |

Spot checks (n_all live -> candidate): CRWV 8->9; F 275->278; SUN 26->31; ET 64->67; 373220.KS 17->19; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->87; NGG 112->118; 7203.T 89->91; BMW.DE 82->86; HSBA.L 239->252; SIE.DE 45->46; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->3

