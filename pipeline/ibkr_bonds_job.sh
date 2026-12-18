#!/bin/bash
# IBKR bond crawler / pricer job (bond-coverage lanes B1 + S2).
#   ibkr_bonds_job.sh crawl    weekly (Sat 12:30 SGT; retry slots Sat 16:00 / 18:30 and Sun 12:30 / 16:00 do nothing
#                              once a full crawl completed this week - crawl --once-a-week, S1 12-18): resolve issuers
#                              + refetch families older than 6 days; giant shelves are never requested whole
#   ibkr_bonds_job.sh price    Tue-Sat 14:30 SGT: TradingView prices first, then ONE IBKR historical request
#                              per remaining bond (cap CAP, default 3000)
#   ibkr_bonds_job.sh finish   one-off catch-up: --retry unverified, --retry deferred,error, then all scopes
# Safety: the Python side refuses to start inside +/-20 min of 23:35 / 03:45 / 04:30 / 05:30 SGT, while
# run_options / engine_options_ibkr runs, when gateway_watch is not OK, when the Gateway RSS is >= its -Xmx - 400 MB
# (3,696 MB at -Xmx4096m) or when the Gateway guard tripped in the last 6 h; it stops at the first sign of Gateway
# distress (exit 3; RSS >= -Xmx + 600 MB is one).
# One instance per mode (pid lock); crawl uses <= 6 requests in flight and price <= 4, so a concurrent
# crawl + price stay <= 10. STOP_AT (HH:MM SGT) is a hard stop.
cd "$(dirname "$0")/.." || exit 1
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3
MODE=${1:-crawl}
STOP=${STOP_AT:-22:45}
# a crawl retry slot that starts past (or within 60 min of) STOP_AT runs to 21:30 instead (ibkr_bonds.py would read a
# passed stop as tomorrow's); only before 20:30, so the new stop is still >= 60 min away
if [ "$MODE" = crawl ]; then
  NOW_M=$((10#$(date +%H) * 60 + 10#$(date +%M)))
  STOP_M=$((10#${STOP%%:*} * 60 + 10#${STOP##*:}))
  if [ $((STOP_M - NOW_M)) -lt 60 ] && [ "$NOW_M" -lt $((20 * 60 + 30)) ]; then STOP=21:30; fi
fi
KIND=$MODE
[ "$MODE" = "finish" ] && KIND=crawl
LOCK=state/bond_coverage/ibkr_crawl/.job.$KIND.lock
mkdir -p state/bond_coverage/ibkr_crawl logs
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; then
  echo "$(date '+%F %T') another ibkr_bonds $KIND job is running (pid $(cat "$LOCK")) - exit"
  exit 0
fi
echo $$ > "$LOCK"
# a killed run may leave the staged-write lock behind; drop it once no ibkr_bonds.py process is left
trap 'rm -f "$LOCK"; pgrep -f "pipeline/ibkr_bonds.py" >/dev/null || rm -f data/bond_sources_staged/.lock_ibkr' EXIT
echo "$(date '+%F %T') ibkr_bonds_job $MODE stop=$STOP"
# FORCE=1 (manual runs only) ignores a guard trip of the last 6 h, after the owner/operator checked the Gateway
F=${FORCE:+--force}
run_crawl() { "$PY" pipeline/ibkr_bonds.py crawl --in-flight 6 --stop-at "$STOP" $F "$@"; }
case "$MODE" in
  crawl)  run_crawl --scope all --once-a-week ;;
  price)  "$PY" pipeline/ibkr_bonds.py price --cap "${CAP:-3000}" --per-company 10 --in-flight "${PRICE_IN_FLIGHT:-4}" \
            --stop-at "$STOP" $F ;;   # PRICE_IN_FLIGHT > 4 only when no crawl can run alongside (sum <= 10)
  finish) run_crawl --scope all --retry unverified --in-flight 4 &&
          run_crawl --scope all --retry deferred,error &&
          run_crawl --scope all ;;
  *) echo "usage: $0 crawl|price|finish"; exit 2 ;;
esac
rc=$?
echo "$(date '+%F %T') ibkr_bonds_job $MODE exit $rc"
exit $rc
