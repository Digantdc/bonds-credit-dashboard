#!/bin/zsh
# Bonds dashboard refresh: scanner pull + build (~1 min), then the websocket history seed detached.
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
# the feeds built above; never breaks the bonds run. Placed before the history seed so the copies never race its writes.
"$PY" "$DIR/pipeline/export_company_pack.py" 2>&1 | tee -a "$LOG"
[[ ${pipestatus[1]:-1} -eq 0 ]] || echo "company pack: WARN export failed (bonds run unaffected)" | tee -a "$LOG"
if [[ $HIST -eq 1 ]]; then
  # detached: 300-600 websocket sessions at concurrency 4 take ~5-10 min; never supervised by an agent
  nohup "$PY" "$DIR/pipeline/history.py" --top 150 >> "$DIR/logs/history_$(date +%Y-%m-%d).log" 2>&1 &
  echo "history seed detached (pid $!) -> logs/history_$(date +%Y-%m-%d).log" | tee -a "$LOG"
fi
echo "=== $(date '+%F %T') done" | tee -a "$LOG"
