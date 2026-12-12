#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Stage 1's two Sonnet additions of 12 December 2026 (PREREGISTRATION.md, "the paragraph alone, and
# a replication of the honest cell"). Each has its own ledger and cap, so the two can run at once.
#   scripts/stage1_sonnet_followups.sh paragraph      # A: framing_reasons, runs 80-94, both kinds
#   scripts/stage1_sonnet_followups.sh costcheck      # B: run 95 of the five arms, honest
#   scripts/stage1_sonnet_followups.sh replication [LAST_RUN]   # B: runs 95 to LAST_RUN (default 124)
# Every line resumes from its records, and waits out the subscription's usage limit by itself. After
# a closed session, run the same command again. Needs FS_THEIR_CODE, the env/ virtualenv and a signed-in `claude` program.
# Run from the repository root.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
. env/bin/activate
OUT=results/stage1
run() {  # run CAP LEDGER PATH ARMS RUNS FILE
  # Loops over usage limits: calls the subscription refused are moved aside (see
  # scripts/strip_limit_failures.py) and sent again after a wait, until the collector exits 0.
  while :; do
    python -B scripts/strip_limit_failures.py "$OUT/$6" >/dev/null
    python -m information_cascades.collect --model-key sonnet-5-5 --model-id claude-sonnet-5-5 \
      --thinking default --via claude-code --spend-cap "$1" --spend-ledger "$OUT/$2" \
      --concurrency "${STAGE1_CONCURRENCY:-10}" --path "$3" --arms "$4" --runs "$5" \
      --out "$OUT/$6" >"$OUT/last-run-$2.txt" 2>&1
    code=$?
    echo "$(date -u +%T) $3 $4 $5 -> exit $code"
    if [ "$code" = 0 ]; then return 0; fi
    if [ "$code" = 3 ]; then echo "spend cap reached"; exit 3; fi
    moved=$(python -B scripts/strip_limit_failures.py "$OUT/$6")
    if [ "$moved" = 0 ]; then tail -5 "$OUT/last-run-$2.txt"; exit "$code"; fi
    echo "$(date -u +%T) usage limit: $moved calls to send again; waiting ${STAGE1_LIMIT_WAIT:-900}s"
    sleep "${STAGE1_LIMIT_WAIT:-900}"
  done
}
FIVE=no_board,baseline,outcome_tallies,framing_reasons,tallies_reasons
case "${1:?paragraph, costcheck or replication}" in
  paragraph)
    run 30 spend-paragraph-alone.jsonl adverse framing_reasons 80-94 sonnet-rigged.jsonl
    run 30 spend-paragraph-alone.jsonl honest framing_reasons 80-94 sonnet-honest.jsonl ;;
  costcheck)
    run 150 spend-replication.jsonl honest "$FIVE" 95-95 sonnet-replication-honest.jsonl ;;
  replication)
    run 150 spend-replication.jsonl honest "$FIVE" "95-${2:-124}" sonnet-replication-honest.jsonl ;;
  *) echo "unknown: $1"; exit 2 ;;
esac
echo "$(date -u +%T) done"
