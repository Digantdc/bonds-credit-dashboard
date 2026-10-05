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
if "$PY" "$DIR/pipeline/build.py" $OFFLINE 2>&1 | tee -a "$LOG"; then
  echo "build OK" | tee -a "$LOG"
else
  echo "build FAIL (last good JSON kept)" | tee -a "$LOG"
fi
# Moody's / Fitch / S&P trails from the bond pages: only issuers whose scanner code moved or whose entry is
# older than 30 days are fetched (a few dozen pages a day), then the feeds are rebuilt from the same raw pull.
if [[ -z "$OFFLINE" ]]; then
  "$PY" "$DIR/pipeline/rating_hist.py" --min-out 1e8 --max-age 30 2>&1 | tee -a "$LOG"
  "$PY" "$DIR/pipeline/build.py" --offline 2>&1 | tail -3 | tee -a "$LOG"
  # the Peers panel's Performance and Fundamentals faces: the cockpit's equity metrics cut to this universe
  "$PY" "$DIR/pipeline/peer_metrics.py" 2>&1 | tee -a "$LOG" || echo "peer_metrics: skipped (cockpit data not built)" | tee -a "$LOG"
fi
# Company pack for the cockpit's Company view (ratings, rating histories, bond curve points, hist copies): reads only
# the feeds built above; never breaks the bonds run. Runs before the history seed so the daily data never waits on it, and
# once more after the seed (below) so the cockpit's bonds_hist copies and `hist` flags carry the fresh series.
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
  "$PY" "$DIR/pipeline/export_company_pack.py" 2>&1 | tee -a "$LOG"
  [[ ${pipestatus[1]:-1} -eq 0 ]] || echo "company pack: WARN post-history export failed (bonds run unaffected)" | tee -a "$LOG"
fi
echo "=== $(date '+%F %T') done" | tee -a "$LOG"
