#!/bin/zsh
# Weekly Asia-Pacific registry bond-list refresh (bond-coverage lane S1). launchd: com.digant.bonds.apac.weekly,
# Sun 10:00 SGT (clear of the Sat 10:30 nation refresh; starts before the Sun 14:00 backup, which only reads files).
# Writes ONLY data/bond_sources_staged/<market>.json (apac_bonds.py --out-dir); the daily bonds run (run_all.sh, 09:30
# Tue-Sat) moves each file live through pipeline/bond_promote.py's no-loss QA gate. A market that fails writes no file.
# Sources: TPEx OpenAPI, Bond Central, SSE/SZSE, HKEX widget, JPX, SGX (<= 1 request/s per host; raw pages cached under
# state/bond_coverage/apac_cache/). China (SSE crawl, ~6 h at the exchange's pace) runs last.
# One instance at a time: data/bond_sources_staged/.lock_apac holds this script's pid (bond_promote.py skips the
# APAC units while it is held). Hard cap APAC_CAP_SECS (default 10 h). A failed market pushes one phone alert.
# Usage: pipeline/apac_weekly_job.sh [market ...]      (default: all six; manual run = what launchd does)
set -u
DIR="$(cd "$(dirname "$0")/.." && pwd)"
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
SP="$DIR/../sp500-dashboard"
DAY="$(date +%Y-%m-%d)"
LOG="$DIR/logs/apac_weekly_$DAY.log"
STAGED="$DIR/data/bond_sources_staged"
LOCK="$STAGED/.lock_apac"
CAP="${APAC_CAP_SECS:-36000}"
MARKETS=("$@")
(( ${#MARKETS[@]} )) || MARKETS=(taiwan india hongkong japan singapore china)
mkdir -p "$DIR/logs" "$STAGED"
if [[ -f "$LOCK" ]] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then
  echo "$(date '+%F %T') apac weekly: another run holds $LOCK (pid $(cat "$LOCK")) - exit" | tee -a "$LOG"
  exit 0
fi
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT
alert_fail() {
  ( cd "$SP" && "$PY" -m cockpit.notify send --title "Bonds: weekly APAC refresh incomplete" \
      --msg "$1 - those markets keep their live files; see bonds-dashboard logs/apac_weekly_$DAY.log" \
      --tags warning --key "bonds-apac-weekly-$DAY" --dedupe 1440 ) >> "$LOG" 2>&1 || true
}
if [[ -r "$SP/pipeline/run_guard.sh" ]]; then
  source "$SP/pipeline/run_guard.sh"
  if ! net_wait 900 www.tpex.org.tw api.bondcentral.in query.sse.com.cn >> "$LOG" 2>&1; then
    echo "$(date '+%F %T') apac weekly: no network after 15 min - skipped" | tee -a "$LOG"
    alert_fail "no network"
    exit 0
  fi
fi
cd "$DIR" || exit 1
echo "=== $(date '+%F %T') apac weekly start: ${MARKETS[*]} -> data/bond_sources_staged (cap ${CAP}s)" | tee -a "$LOG"
/usr/bin/perl -e 'alarm shift; exec @ARGV' "$CAP" "$PY" "$DIR/pipeline/apac_bonds.py" "${MARKETS[@]}" \
  --out-dir "$STAGED" >> "$LOG" 2>&1
rc=$?
failed="$(grep -E "^[0-9:]+ [a-z]+: (FAILED|BLOCKED)" "$LOG" | sed -E 's/^[0-9:]+ ([a-z]+):.*/\1/' | sort -u | tr '\n' ' ')"
if [[ $rc -eq 0 ]]; then
  echo "=== $(date '+%F %T') apac weekly done: staged for the next bonds run's QA gate" | tee -a "$LOG"
else
  echo "=== $(date '+%F %T') apac weekly rc=$rc (142 = hit the cap); failed/blocked: ${failed:-?}" | tee -a "$LOG"
  alert_fail "rc=$rc, failed: ${failed:-?}"
fi
exit $rc
