#!/bin/zsh
# Weekly FIRDS + GLEIF bond-list refresh (bond-coverage lane S1). launchd: com.digant.bonds.firds.weekly, Sat 20:00 SGT.
# Writes ONLY data/bond_sources_staged/ (firds.json + lei/{company_lei,group_leis,group_listed_children}.json); the daily
# bonds run (run_all.sh, 09:30 Tue-Sat) moves them live through pipeline/bond_promote.py's no-loss QA gate.
# Downloads (owner-approved 2026-10-14): ESMA FIRDS FULINS_D + daily DLTINS since it, FCA FIRDS FULINS_D, GLEIF Level 2
# rr + ISIN-LEI + MIC-LEI maps (never the Level 1 golden copy). Each set lands in its own new dir under data/downloads/,
# is parsed with python3 -I and its zips are deleted after the parse (firds_bonds.py). No IBKR use.
# One instance at a time: data/bond_sources_staged/.lock_firds holds this script's pid (bond_promote.py skips the
# FIRDS unit while it is held). Hard cap FIRDS_CAP_SECS (default 4 h). A failed run pushes one phone alert.
# Usage: pipeline/firds_weekly_job.sh            (manual run = the same thing launchd does)
set -u
DIR="$(cd "$(dirname "$0")/.." && pwd)"
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
SP="$DIR/../sp500-dashboard"
DAY="$(date +%Y-%m-%d)"
LOG="$DIR/logs/firds_weekly_$DAY.log"
STAGED="$DIR/data/bond_sources_staged"
LOCK="$STAGED/.lock_firds"
CAP="${FIRDS_CAP_SECS:-14400}"
mkdir -p "$DIR/logs" "$STAGED"
if [[ -f "$LOCK" ]] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then
  echo "$(date '+%F %T') firds weekly: another run holds $LOCK (pid $(cat "$LOCK")) - exit" | tee -a "$LOG"
  exit 0
fi
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT
alert_fail() {   # one phone push per failed day (cockpit/notify.py: ntfy, dedupe by key, never raises)
  ( cd "$SP" && "$PY" -m cockpit.notify send --title "Bonds: weekly FIRDS refresh failed" \
      --msg "$1 - live bond sources unchanged; see bonds-dashboard logs/firds_weekly_$DAY.log" \
      --tags warning --key "bonds-firds-weekly-$DAY" --dedupe 1440 ) >> "$LOG" 2>&1 || true
}
if [[ -r "$SP/pipeline/run_guard.sh" ]]; then
  source "$SP/pipeline/run_guard.sh"
  keep_awake_while_running
  if ! net_wait 900 registers.esma.europa.eu api.data.fca.org.uk api.gleif.org >> "$LOG" 2>&1; then
    echo "$(date '+%F %T') firds weekly: no network after 15 min - skipped" | tee -a "$LOG"
    alert_fail "no network"
    exit 0
  fi
fi
cd "$DIR" || exit 1
echo "=== $(date '+%F %T') firds weekly start: firds_bonds.py run --staged (cap ${CAP}s)" | tee -a "$LOG"
/usr/bin/perl -e 'alarm shift; exec @ARGV' "$CAP" "$PY" -I "$DIR/pipeline/firds_bonds.py" run --staged >> "$LOG" 2>&1
rc=$?
if [[ $rc -eq 0 ]]; then
  "$PY" -I "$DIR/pipeline/firds_bonds.py" status --staged 2>&1 | grep -E "bond_sources_staged|firds.json:|esma full" | tee -a "$LOG"
  echo "=== $(date '+%F %T') firds weekly done: staged for the next bonds run's QA gate" | tee -a "$LOG"
else
  echo "=== $(date '+%F %T') firds weekly FAILED rc=$rc (142 = hit the cap); staged files from this run are partial or absent" | tee -a "$LOG"
  alert_fail "rc=$rc"
fi
exit $rc
