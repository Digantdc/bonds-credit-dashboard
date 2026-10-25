# Bond-source promotion 2026-10-15 - ibkr: PROMOTED

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 6774c89f, 3695 rows; web_public equal: True). Control (the sources live before this run, no candidate): 44,727 bonds, pack rows 3,700, losses {'capped': 11}, unexplained 0, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## ibkr: PROMOTED

Files: ibkr.json (53941 rows/entries, md5 584ecbee), ibkr_giants.json (265297 rows/entries, md5 b59a98d9)


Candidate: master 48,703 bonds / 3,711 companies (control 44,727 bonds / 3,700 rows: the sources as they stood when this unit was judged); pack rows 3,695 (live) -> 3,711; losses 236 {'capped': 216, 'merged_twin': 20}; FIRDS bonds 32,273, attribution errors 0 (control 0).


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,533 | 1,545 | 21,316 | 22,846 |
| China | 449 | 449 | 1,874 | 1,982 |
| Taiwan | 236 | 236 | 1,301 | 1,354 |
| India | 205 | 205 | 2,480 | 2,483 |
| Canada | 138 | 138 | 1,057 | 1,119 |
| UK | 130 | 130 | 1,891 | 1,904 |
| Hong Kong | 117 | 117 | 656 | 1,046 |
| France | 104 | 104 | 3,061 | 3,119 |
| Japan | 101 | 101 | 1,484 | 2,203 |
| Sweden | 96 | 98 | 871 | 1,009 |
| Switzerland | 89 | 89 | 1,122 | 1,239 |
| Germany | 87 | 87 | 2,175 | 2,199 |
| Norway | 64 | 64 | 675 | 894 |
| Australia | 62 | 63 | 1,091 | 1,138 |
| Italy | 54 | 54 | 1,134 | 1,259 |
| Singapore | 48 | 48 | 282 | 318 |
| Spain | 41 | 41 | 522 | 540 |
| Korea | 31 | 32 | 378 | 611 |
| Finland | 31 | 31 | 444 | 445 |
| Poland | 28 | 28 | 98 | 143 |
| Netherlands | 26 | 26 | 204 | 223 |
| Denmark | 25 | 25 | 582 | 698 |

Spot checks (n_all live -> candidate): CRWV 9->9; F 280->282; SUN 26->26; ET 63->63; 373220.KS 17->17; 051910.KS 7->17; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 115->115; 7203.T 98->98; BMW.DE 88->88; HSBA.L 243->243; SIE.DE 45->45; AVB 17->17; EQR 12->12; 600036.SS 6->6; ROL 1->1

