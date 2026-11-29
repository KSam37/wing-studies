#!/usr/bin/env bash
# Keep the Top tab's optimized wings current, unattended.
#
#   bash tools/optimize_tops_watch.sh [WORKERS] [INTERVAL_S]
#
# Every INTERVAL_S seconds (default 1800), once no other "python -m wingstudy..." run is going and no queue holds
# outputs/.queue-lock (two checks 5 minutes apart), it copies finished refine_top summaries from outputs/fine-top/ to atlas/fine-top/, asks
# wingstudy.optimize_tops whether any top wing (best single-sheet wing per frequency and torque budget) has not been
# optimized on the fine mesh, and if so optimizes it. New atlas/fine-top summaries are committed and pushed to main,
# and CI rebuilds the site. Log: outputs/optimize-tops-watch.log. Stop it by killing the bash process.
set -u
cd "$(dirname "$0")/.."
W=${1:-21}
INTERVAL=${2:-1800}
PY=${PY:-/c/Users/SamKi/AppData/Local/WingStudies/environments/2e1977f87f88a0c1/Scripts/python.exe}
export PYTHONPATH=. PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1 NUMBA_CACHE_DIR="${LOCALAPPDATA:-}/WingStudies/numba"
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1

busy() {
  powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\").CommandLine" 2>/dev/null \
    | grep -- "-m wingstudy" | grep -v "optimize_tops" | grep -c .
}
log() { echo "$(date '+%F %T') $*"; }

while true; do
  quiet=0
  while [ $quiet -lt 2 ]; do
    if [ "$(busy)" -eq 0 ] && [ ! -f outputs/.queue-lock ]; then quiet=$((quiet + 1)); else quiet=0; fi
    [ $quiet -lt 2 ] && sleep 300
  done
  for s in outputs/fine-top/*/summary.json; do         # runs that finished while the machine was busy
    [ -f "$s" ] || continue
    d="atlas/fine-top/$(basename "$(dirname "$s")")"
    if ! cmp -s "$s" "$d/summary.json"; then mkdir -p "$d"; cp "$s" "$d/summary.json"; log "copied $s"; fi
  done
  if "$PY" -m wingstudy.optimize_tops --check > outputs/optimize-tops-check.log 2>&1; then
    log "new top wings to optimize"
    "$PY" -m wingstudy.optimize_tops --workers "$W" > "outputs/optimize-tops-$(date +%Y%m%d-%H%M).log" 2>&1
    log "optimize_tops exit $?"
  fi
  if [ -n "$(git status --porcelain atlas/fine-top)" ]; then
    git add atlas/fine-top && git commit -q -m "Optimized top wings on the fine mesh (optimize_tops_watch)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git push -q origin main && log "pushed $(git rev-parse --short HEAD)"
  fi
  sleep "$INTERVAL"
done
