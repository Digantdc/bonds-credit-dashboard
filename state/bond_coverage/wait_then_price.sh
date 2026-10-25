#!/bin/zsh
# 2026-10-16: wait for the options run to finish, then one guarded IBKR price pass (TV first, then HMDS) before noon.
cd "$(dirname "$0")/../.."
while pgrep -f run_options.sh >/dev/null; do
  [[ $(date +%H%M) -ge 1130 ]] && { echo "$(date '+%F %T') options still running at 11:30 - leaving pricing to the 14:30 job"; exit 0; }
  sleep 60
done
echo "$(date '+%F %T') options done - starting price pass"
STOP_AT=11:40 CAP=6000 pipeline/ibkr_bonds_job.sh price
echo "$(date '+%F %T') price pass exit $?"
