# Bond-source promotion 2026-10-16 - ibkr: PROMOTED

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 ecf5708f, 3717 rows; web_public equal: True). Control (the sources live before this run, no candidate): 49,225 bonds, pack rows 3,717, losses {}, unexplained 0, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## ibkr: PROMOTED

Files: ibkr.json (53847 rows/entries, md5 dcc5d5c6), ibkr_giants.json (264617 rows/entries, md5 ab6d1b72)


Candidate: master 49,240 bonds / 3,717 companies (control 49,225 bonds / 3,717 rows: the sources as they stood when this unit was judged); pack rows 3,717 (live) -> 3,717; losses 10 {'capped': 10}; FIRDS bonds 32,405, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,557 | 23,158 | 23,172 |
| Italy | 54 | 54 | 1,259 | 1,260 |

Spot checks (n_all live -> candidate): CRWV 9->9; F 282->282; SUN 26->26; ET 63->63; 373220.KS 17->17; 051910.KS 17->17; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->99; BMW.DE 93->93; HSBA.L 243->243; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

