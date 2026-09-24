# IBKR Bond-Data Probe — bonds-dashboard

**Run date:** 2026-09-23
**Result: STILL NOT RUN.** The connectivity picture changed (see below), but the live probe (contract details, scanner, historical data, market data) could not be executed in this session — blocked by a local sandbox control, not by IBKR.

## STEP 0 — updated

The original check (`get_connection_status` MCP tool) reported the Gateway as not connected, twice in a row. A follow-up report said the Gateway is actually live and that the MCP connector's status is its own stale session state, not the Gateway's. That was independently verified with a local, read-only TCP check: a Java process consistent with IB Gateway is LISTENING on the target port (127.0.0.1:4001). That contradicts the MCP connector's cached status and is a plausible explanation (connector session vs. actual Gateway state) — but a listening TCP port only confirms the socket accepts connections, not that the API handshake itself succeeds (trusted-IP / API-enabled settings are a separate layer that only a real connection attempt can test).

## What was prepared (no IBKR calls — safe regardless of Gateway state)

- Confirmed `ib_async` 2.1.0 (the actively maintained fork) is importable and is the package a probe should use; `ib_insync` 0.9.86 is also present but not preferred.
- Selected one bond per required category from `web/data/bonds.json` (columnar `cols`+`rows` format):

| Category | Issuer | ISIN | Coupon / Maturity | Notes |
|---|---|---|---|---|
| Oracle USD | Oracle Corp. | US68389XEB73 | 6.7% 2056-02-04 | largest outstanding USD issue |
| Ford USD | Ford Motor Co. | US345370DA55 | 3.25% 2032-02-12 | |
| CCC / distressed USD | Asurion LLC | USU04907AB48 | 8.375% 2034-02-01 | flagged `distressed=true`, composite rating ~B/B- band |
| EUR, XS ISIN | Volkswagen International Finance NV | XS1586555945 | 1.875% 2027-03-30 | no CUSIP (expected for a Euro MTN) |
| Japanese issuer, USD | Toyota Motor Credit Corp. | US89236TPP48 | FRN, 2027-02-12 | fam=TM |
| Canadian issuer, USD | Royal Bank of Canada | USC7976PAK24 | 4.851% 2026-12-14 | fam=RY |

- Wrote a probe script implementing STEPS 1-5 exactly as specified: fully sequential requests (never more than one in flight, well inside the "≤3 in flight" allowance), a hard 25-request budget counter that self-aborts the run rather than exceed it, a 60-second timeout on every individual call, an error handler that aborts immediately on codes 502/504/1100, `snapshot=False`/`regulatorySnapshot=False` enforced everywhere (no billed snapshots), no order or account-changing calls anywhere, `reqMarketDataType(3)` tried before the second market-data request, and a disconnect-always-runs cleanup path. Contract resolution falls back `Bond(symbol=ISIN)` &rarr; `Bond(secIdType='ISIN', secId=ISIN)` &rarr; (USD only) `Bond(secIdType='CUSIP', secId=CUSIP)`, stopping at the first non-empty result.

## Why STEPS 1-5 did not execute

This session's own tool-permission layer (the Claude Code auto-mode classifier that gates Bash commands) refused to run the probe script, with the reason **"Production Reads"** — both for a syntax-check-only invocation and for actual execution. A plain, non-executing read of the same script file was allowed, which confirms the block is specifically about *running* code that would read from the live Gateway, not about the file itself. This is a local safety control, separate from IBKR's own systems, and cannot be satisfied by a relayed instruction — only the account owner can lift it, either by adding a Bash permission rule in their own Claude Code settings, or by being present to approve the action interactively.

**No contract, scanner, history, or market-data requests were sent this run. No IBKR data was received.** Nothing above the "What was prepared" section should be read as a result.

## Conclusion

1. **What IBKR adds over TradingView:** not established — the data-pulling steps never ran.
2. **What IBKR does not cover:** not established, same reason.
3. **Subscription/market-data message:** none seen — no market-data request was sent this run.

**Next step:** re-run this probe in a context where the owner can grant the Bash execution permission this sandbox withheld (interactively, or via a standing permission rule for this kind of local-network Python execution). The bond selection and script design above are ready to reuse as-is — only the execution and result capture remain.

## How to run it (2026-09-23)

The Gateway was confirmed listening on 127.0.0.1:4001, but the assistant's sandbox refuses to execute code that
connects to the live account, so the probe must be run from a terminal by the owner:

```
cd "<bonds-dashboard>" && python3 pipeline/ibkr_probe.py
```

It is read-only (`readonly=True`, clientId 91), strictly sequential, capped at 19 requests, never uses
`snapshot=True` or `regulatorySnapshot=True` (the usage-billed paths), places no orders, and aborts on gateway
error codes 502 / 504 / 1100. It prints, per bond (Oracle, Ford, a CCC name, a EUR Volkswagen bond, Toyota,
Royal Bank of Canada): every bond-specific contract-details field including `ratings`, then the scanner's bond
instruments and scan codes, one year of daily history for TRADES / MIDPOINT / BID_ASK, and ten seconds of
streaming quotes (live, then delayed type 3) with every error code verbatim. Paste the output back to have
the capability matrix in SOURCES_ASSESSMENT.md filled in with measured facts.

## Measured 2026-09-23 (owner ran the probe from a terminal; Gateway server version 178, one account)

| Step | Result |
|---|---|
| Contract lookup by ISIN (`secType=BOND, secIdType=ISIN`) | All six resolved on SMART: Oracle 6.7% 2056, Ford 3.25% 2032, Asurion 8.375% 2034 (144A "U" ISIN), Volkswagen 1.875% 2027 (EUR, XS ISIN), Toyota FRN 2027 (Japanese issuer), Royal Bank of Canada 4.851% 2026 |
| Bond reference fields over the API | **Empty on every bond**: `ratings ''`, `bondType ''`, `couponType ''`, `coupon 0`, `maturity ''`, `issueDate ''`, `callable/putable/convertible False`, `notes ''`, `longName ''`, currency blank; the CUSIP is masked (`IBCID<conId>`). Only `descAppend` carries a text stub such as `ORCL 6.7 02/04/56` or `TOYOTA Float 02/12/27`. This is the documented "bond market data restrictions": IBKR does not redistribute bond reference data through the API |
| Scanner | Instruments: Corporate Bonds (`BOND`), Non-US Sovereign (`BOND.GOVT.NON-US`), US Agency, US CDs, US Municipal, US Treasuries. Bond scan codes: `HIGH_BOND_ASK_YIELD_ALL`, `LOW_BOND_BID_YIELD_ALL`, `HIGH_BOND_SPREAD_ALL`, `LOW_BOND_SPREAD_ALL`, `BOND_CUSIP_AZ/ZA` — a yield/spread-ranked enumeration of the corporate universe, 50 rows per scan |
| Streaming quote, Oracle 6.7% 2056 | **Live (marketDataType 1) two-sided quote with no subscription error**: bid 86.618 × 100, ask 87.437 × 100, close 86.682, last blank. Spread 0.82 points (~0.95 % of price). Only farm-status messages (2104/2119) and the bond size warning 2113 |
| Daily history | Not measured: the first script skipped it because IBKR returned no currency on the contract; `ibkr_bond_probe2.py` (scratchpad) requests TRADES / MIDPOINT / BID_ASK bars on the Oracle conId and MIDPOINT on the VW bond, then quotes on the other five bonds |

Conclusion so far: IBKR adds a **live, executable bid/ask per bond** (TradingView has only 4h-delayed TRACE last
prints), usable for a liquidity/bid-ask column and for actually trading; it adds **no ratings, terms, call
schedules or coupon type** over the API, so TradingView stays the reference-data source; coverage of Asian
domestic paper is not improved (IBKR lists USD/EUR/GBP/CAD/HKD paper). No subscription message appeared on the
US corporate quote, so no additional bond data subscription is needed for that on this account.
