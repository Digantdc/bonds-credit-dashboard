#!/bin/zsh
# Bonds dashboard refresh: scanner pull + build, rating trails, peer metrics, company pack, then the websocket history
# seed in the FOREGROUND (last, so the daily data never waits on it) and a company-pack re-export that ships the fresh series.
# Usage: ./run_all.sh [--offline] [--no-history]
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
LOG="$DIR/logs/run_$(date +%Y-%m-%d).log"
mkdir -p "$DIR/logs"
OFFLINE=""; HIST=1
for a in "$@"; do
  [[ "$a" == "--offline" ]] && OFFLINE="--offline"
  [[ "$a" == "--no-history" ]] && HIST=0
done
# Idle-sleep assertion for THIS run only (caffeinate -i -w $$, released when the script exits; contract in run_guard.sh), so a
# lid-closed dark-wake window cannot end mid-run. A normal run is ~10-15 min; the Mac is held awake that long and no longer.
SP="$DIR/../sp500-dashboard"
if [[ -r "$SP/pipeline/run_guard.sh" ]]; then
  source "$SP/pipeline/run_guard.sh"
  keep_awake_while_running
fi
echo "=== $(date '+%F %T') build start" | tee -a "$LOG"
# European prices (2026-12-23): the bond screener stopped serving the European listings on 2026-11-11, TradingView's quote feed
# still does -> data/raw_eu/quotes.json, which build.py lays over the carried rows (about a minute, ~20 websocket sessions,
# free). Before the build, so prices and curves are from the same session. Never fatal: a failed pull keeps the stored
# prices, and the Cockpit's catchup.py flags the European date once it is more than 3 sessions old.
if [[ -z "$OFFLINE" ]]; then
  /usr/bin/perl -e 'alarm shift; exec @ARGV' 300 "$PY" "$DIR/pipeline/eu_quotes.py" 2>&1 | tail -n 3 | tee -a "$LOG" || true
fi
if "$PY" "$DIR/pipeline/build.py" $OFFLINE 2>&1 | tee -a "$LOG"; then
  echo "build OK" | tee -a "$LOG"
else
  echo "build FAIL (last good JSON kept)" | tee -a "$LOG"
fi
# Curve tab secondary views (2026-10-23, lane w1-bonds-nation): the weekly Treasury curve history (web/data/curve_hist.json,
# from the Cockpit's TradingView history store; no network, so it runs --offline too) and the CVW / S3D chart-view copies
# synced from the Cockpit (sp500-dashboard/pipeline/sync_cvw.sh). Never fatal; existing outputs untouched.
"$PY" "$DIR/pipeline/curve_hist.py" 2>&1 | tail -1 | tee -a "$LOG" || true
bash "$SP/pipeline/sync_cvw.sh" --quiet 2>&1 | tee -a "$LOG" || true
# Sovereign tab (2026-10-25, SOVEREIGN_DEBT_STATE.md): government debt, interest, debt dynamics, holders, who-owns-whom and the
# 22 sovereign curves -> web/data/sovereign/{debt,holders,bilateral,curves}.json (IMF / US Treasury / NY Fed / Bank of Japan /
# Eurostat / World Bank / BIS, cached raw pulls; curves from the Cockpit's TradingView history store). Works --offline from the
# cache. Never fatal; a failing source keeps its last good fields.
"$PY" "$DIR/pipeline/sovereign/build.py" $OFFLINE 2>&1 | tail -n 2 | tee -a "$LOG" || true
# Moody's / Fitch / S&P trails from the bond pages: only issuers whose scanner code moved or whose entry is
# older than 30 days are fetched (a few dozen pages a day), then the feeds are rebuilt from the same raw pull.
if [[ -z "$OFFLINE" ]]; then
  # Last trades of the US bonds the build above has no two-sided IBKR quote for (2026-12-24, ~660 of them, seconds)
  # -> data/raw_us/quotes.json; the --offline rebuild below lays them over the rows. Never fatal, like eu_quotes.py.
  /usr/bin/perl -e 'alarm shift; exec @ARGV' 180 "$PY" "$DIR/pipeline/us_quotes.py" 2>&1 | tail -n 3 | tee -a "$LOG" || true
  "$PY" "$DIR/pipeline/rating_hist.py" --min-out 1e8 --max-age 30 2>&1 | tee -a "$LOG"
  "$PY" "$DIR/pipeline/build.py" --offline 2>&1 | tail -3 | tee -a "$LOG"
  # the Peers panel's Performance and Fundamentals faces: the cockpit's equity metrics cut to this universe
  "$PY" "$DIR/pipeline/peer_metrics.py" 2>&1 | tee -a "$LOG" || echo "peer_metrics: skipped (cockpit data not built)" | tee -a "$LOG"
fi
# Bond-source promotion (bond-coverage S1): the weekly FIRDS / APAC / IBKR refreshes write data/bond_sources_staged/;
# bond_promote.py moves a staged file into data/bond_sources/ only when the QA gate (bond_qa.py vs the pack LIVE on the
# website) finds no unexplained loss; a held file stays staged (report + phone push). Never fatal; capped at 20 min;
# skipped offline (the gate needs the live pack). Full log: logs/bond_promote.log.
if [[ -z "$OFFLINE" ]]; then
  /usr/bin/perl -e 'alarm shift; exec @ARGV' "${PROMOTE_CAP_SECS:-1200}" "$PY" "$DIR/pipeline/bond_promote.py" 2>&1 \
    | tail -n 15 | tee -a "$LOG" || true
fi
# Company pack for the cockpit's Company view (ratings, rating histories, bond curve points, hist copies): reads only
# the feeds built above; never breaks the bonds run. Runs before the history seed so the daily data never waits on it, and
# once more after the seed (below) so the cockpit's bonds_hist copies and `hist` flags carry the fresh series.
# Bond master (bond-coverage B4): every bond of every Cockpit company from data/bond_sources/*.json + the feeds above ->
# data/bond_master.json, merged by the export below (state/bond_coverage/MERGE_HOLD keeps the merge staged). Never fatal:
# on failure the export keeps the last master, or none.
"$PY" "$DIR/pipeline/bond_master.py" 2>&1 | tail -3 | tee -a "$LOG" || true
"$PY" "$DIR/pipeline/export_company_pack.py" 2>&1 | tee -a "$LOG"
[[ ${pipestatus[1]:-1} -eq 0 ]] || echo "company pack: WARN export failed (bonds run unaffected)" | tee -a "$LOG"
if [[ $HIST -eq 1 ]]; then
  # FOREGROUND and last. It used to be `nohup ... &`: launchd kills whatever is left in the job's process group when this
  # script exits, so the detached seed died within a second of launch on every scheduled run from 2026-09-24 (0-byte
  # history logs, hist/_index.json frozen at 09-23). Do not detach it again; the plist stays as is. 300-600 websocket sessions
  # at concurrency 4 take ~5-10 min. The perl alarm survives exec and caps a hung seed so it cannot hold the launchd label
  # past the next slot (history.py writes its files only after all pulls, so a capped run leaves hist/ untouched).
  HDAY="$(date +%Y-%m-%d)"; HLOG="$DIR/logs/history_$HDAY.log"; HCAP="${HIST_CAP_SECS:-2700}"
  echo "history seed start (foreground, ${HCAP}s cap) -> logs/history_$HDAY.log" | tee -a "$LOG"
  /usr/bin/perl -e 'alarm shift; exec @ARGV' "$HCAP" "$PY" "$DIR/pipeline/history.py" --top 150 >> "$HLOG" 2>&1
  hrc=$?
  hlast="$(tail -n 1 "$HLOG" 2>/dev/null)"
  if [[ $hrc -eq 0 && "$hlast" == "history: 0/"[1-9]* ]]; then
    echo "history seed: WARN nothing pulled ($hlast); TradingView websocket down? hist/ files unchanged" | tee -a "$LOG"
  elif [[ $hrc -eq 0 && "$hlast" == history:*pulled* ]]; then
    echo "$hlast" | tee -a "$LOG"
  else
    echo "history seed: WARN rc=$hrc (142 = hit the cap), last log line: ${hlast:-none}; hist/ keeps its last good files" | tee -a "$LOG"
  fi
  # the pack copies hist/ into the cockpit's bonds_hist/ and sets each row's `hist` flag: re-export now that hist/ is fresh
  "$PY" "$DIR/pipeline/bond_master.py" 2>&1 | tail -3 | tee -a "$LOG" || true
  "$PY" "$DIR/pipeline/export_company_pack.py" 2>&1 | tee -a "$LOG"
  [[ ${pipestatus[1]:-1} -eq 0 ]] || echo "company pack: WARN post-history export failed (bonds run unaffected)" | tee -a "$LOG"
fi
# Credit stress watch (2026-12-07): Oracle + CoreWeave senior notes -> web/data/stress_watch.json (yield, spread over the
# matching Treasury, 1-day change) from TradingView chart bars (~20 short websocket sessions, free). Never fatal; a failed
# pull keeps the last good file. The Home card is localhost-only until web/stress_watch.js PUBLIC_ON.
if [[ -z "$OFFLINE" ]]; then
  "$PY" "$DIR/pipeline/stress_watch.py" 2>&1 | tail -n 2 | tee -a "$LOG" || true
fi
# Rate path (BUILD-DEC2, 2026-12-15): CBOT 30-Day Fed Funds futures (ZQ) -> web/data/fed_path.json (meeting-by-meeting implied
# rate, FedWatch-style odds, bucket price hits) for the Decide tab and the public /macro/fed-path/ page. One scanner call + ~19
# short TradingView websocket sessions + the federalreserve.gov FOMC calendar, all free. Never fatal; a failed pull keeps the
# last good file. Runs after bonds.json / curve.json / curve_hist.json are rebuilt (it reads their durations and betas).
if [[ -z "$OFFLINE" ]]; then
  "$PY" "$DIR/pipeline/fed_path.py" 2>&1 | tail -n 1 | tee -a "$LOG" || true
fi
# Invest tab (2026-12-23): yields, exchange rates, credit indices and lending standards (about 55 short TradingView websocket
# sessions, free), then web/data/invest/ (country ladders, payoff history, entry tests, every priced company bond, Treasury and
# SGS lists). About 30 s. Never fatal: a failed step keeps the last good files. Reads what the stages above built.
# Public since 2026-12-23, so the publish step below ships it daily (all but _local.json, made from the licensed ICE indices). docs/INVEST.md.
( cd "$DIR/pipeline" && /usr/bin/perl -e 'alarm shift; exec @ARGV' 300 "$PY" -m invest.series $OFFLINE ) 2>&1 | tail -n 1 | tee -a "$LOG"
( cd "$DIR/pipeline" && /usr/bin/perl -e 'alarm shift; exec @ARGV' 300 "$PY" -W ignore -m invest.build $OFFLINE ) 2>&1 | tail -n 1 | tee -a "$LOG"
[[ ${pipestatus[1]:-1} -eq 0 ]] || echo "invest build: WARN failed (last good files kept; bonds run unaffected)" | tee -a "$LOG"
# Publish (2026-10-14): the public /bonds/ section only moved when the cockpit next published (the 21:00 gap job),
# so markets.digantdc.com/bonds/ ran ~11 h behind this job every day. The cockpit's deploy_public.sh copies bonds/data
# with everything else (data files only while its .deploy-hold is up) — never fatal for the bonds run.
# QA publish gate (2026-12-07, Phase-2 batch A step 2): this path published with no gate. Same rule as the cockpit close
# job (qa_checks.py --publish-gate: only wrong-value REDs block, PUBLISH_ADVISORY never does); ~15 s. On a block the bonds
# data stays local and the next gated publish ships it.
BQA_RC=0
( cd "$SP" && "$PY" pipeline/qa_checks.py --publish-gate >/dev/null 2>&1 ) || BQA_RC=$?
if [[ $BQA_RC -ne 0 ]]; then
  echo "publish: QA gate BLOCK (qa_checks.py exit $BQA_RC; see sp500-dashboard/web/data/qa_report.json) — bonds not published" | tee -a "$LOG"
else
PUBLISH_STRICT=0 DEPLOY_CALLER=bonds bash "$DIR/../sp500-dashboard/deploy_public.sh" 2>&1 | grep -E "stage_public|Uploaded|publish:|HELD|deploy_lock" | tee -a "$LOG"
fi
# Collapsed-pull guard (2026-10-24): while build.py serves a fallback raw (state/pull_degraded.json), repeat its WARN near the
# end of the run so the tail `cockpit brief` grades (last 60 lines of launchd_daily.log) reads AMBER, not GREEN.
if [[ -s "$DIR/state/pull_degraded.json" ]]; then
  echo "bonds pull: WARN $("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1]))["warn"])' "$DIR/state/pull_degraded.json")" | tee -a "$LOG"
fi
echo "=== $(date '+%F %T') done" | tee -a "$LOG"
