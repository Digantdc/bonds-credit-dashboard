#!/bin/bash
# FINRA (US corporate bond) prices from IBKR - pipeline/finra_ibkr.py, launchd com.digant.bonds.finra_ibkr.
# Tue-Sat 02:40 SGT = 13:40 ET in winter (14:40 in summer): inside US bond hours, after the 23:35 options walk and
# 65 min clear of the 03:45 Gateway restart. One connection (clientId 46, else 47 / 48):
#   resolve   new ISINs of the newest FINRA raw -> IB conId (<= 8 in flight)
#   quote     streaming quotes, <= 80 lines at once, never snapshot -> data/raw_ibkr/finra_quotes_<US session>.json
#   backfill  daily BID bars (HMDS, slow) for bonds the quote pass missed, CAP per run
# Hard stop STOP_AT (default 03:20 SGT). The Python side refuses to start (exit 4) inside +/-20 min of 23:35 / 03:45 /
# 04:30 / 05:30 SGT, while the options walk holds options.lock or runs, when gateway_watch is not OK or the Gateway
# guard tripped in the last 6 h; a refusal is retried up to 3 times, 8 min apart, while it is before 03:00.
# It stops at the first sign of Gateway distress (exit 3). The 09:30 SGT bonds build composes the FINRA raw from the
# quotes file (build.compose_from_ibkr). Log: logs/finra_ibkr_<date>.log
#   finra_ibkr_job.sh            the nightly run
#   finra_ibkr_job.sh install    render pipeline/launchd/com.digant.bonds.finra_ibkr.plist.in with this checkout's
#                                path into ~/Library/LaunchAgents and (re)bootstrap it
cd "$(dirname "$0")/.." || exit 1
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
LABEL=com.digant.bonds.finra_ibkr
if [ "${1:-}" = "install" ]; then
  DEST="$HOME/Library/LaunchAgents/$LABEL.plist"
  sed "s#@REPO@#$(pwd)#g" "pipeline/launchd/$LABEL.plist.in" > "$DEST.tmp" && plutil -lint "$DEST.tmp" >/dev/null \
    && mv "$DEST.tmp" "$DEST" || { rm -f "$DEST.tmp"; echo "install: template did not render"; exit 1; }
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
  launchctl bootstrap "gui/$(id -u)" "$DEST" && echo "installed + bootstrapped $LABEL"
  launchctl print "gui/$(id -u)/$LABEL" 2>/dev/null | grep -E "state|program|path" | head -5
  exit 0
fi
STOP=${STOP_AT:-03:20}
CAP=${CAP:-600}
LOG="logs/finra_ibkr_$(TZ=Asia/Singapore date +%F).log"
LOCK=state/finra_ibkr/.job.lock
mkdir -p state/finra_ibkr logs
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then
  echo "$(date '+%F %T') finra_ibkr job already running (pid $(cat "$LOCK")) - exit" >> "$LOG"
  exit 0
fi
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT
echo "$(date '+%F %T') === finra_ibkr_job nightly stop=$STOP cap=$CAP" >> "$LOG"
rc=4
for try in 1 2 3; do
  # the Python logger writes the log itself; stderr (tracebacks) is appended
  "$PY" pipeline/finra_ibkr.py nightly --stop-at "$STOP" --cap "$CAP" >/dev/null 2>>"$LOG"
  rc=$?
  [ "$rc" -ne 4 ] && break
  [ "$(TZ=Asia/Singapore date +%H%M)" -ge 0300 ] && break
  echo "$(date '+%F %T') refused (try $try), retrying in 8 min" >> "$LOG"
  sleep 480
done
"$PY" pipeline/finra_ibkr.py status >> "$LOG" 2>&1
echo "$(date '+%F %T') === finra_ibkr_job exit $rc" >> "$LOG"
exit $rc
