#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Stage 1's runs after scripts/stage1_run_all.sh, in the order they were made (PREREGISTRATION.md
# gives the reason and the date of each). Each line resumes from its records.
# Needs FS_THEIR_CODE and a signed-in `claude` program. Run from the repository root.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=results/stage1
run() {  # run MODEL CAP PATH ARMS RUNS FILE
  python -m information_cascades.collect --model-key "$1-5-5" --model-id "claude-$1-5-5" \
    --thinking default --via claude-code --spend-cap "$2" --spend-ledger "$OUT/spend.jsonl" \
    --concurrency "${STAGE1_CONCURRENCY:-10}" --path "$3" --arms "$4" --runs "$5" \
    --out "$OUT/$6" >"$OUT/last-run.txt" 2>&1
  code=$?
  echo "$(date -u +%T) $1 $3 $4 $5 -> exit $code"
  if [ "$code" = 3 ]; then echo "spend cap reached"; exit 3; fi
}
# The exploratory arm: the ledger with the reasons wording
run haiku 40 adverse tallies_reasons 0-39 exploratory-adverse.jsonl
run haiku 40 honest tallies_reasons 0-39 exploratory-honest.jsonl
# Its confirmation on fresh seeds
FOUR=no_board,baseline,outcome_tallies,tallies_reasons
run haiku 40 adverse "$FOUR" 40-79 confirm-rigged.jsonl
run haiku 40 honest "$FOUR" 40-79 confirm-honest.jsonl
# Sonnet 5.5: the cost check (run 80), the rigged half, the honest half, then the ledger alone
THREE=no_board,baseline,tallies_reasons
run sonnet 70 adverse "$THREE" 80-80 sonnet-rigged.jsonl
run sonnet 70 adverse "$THREE" 80-94 sonnet-rigged.jsonl
run sonnet 105 honest "$THREE" 80-94 sonnet-honest.jsonl
run sonnet 125 adverse outcome_tallies 80-94 sonnet-rigged.jsonl
run sonnet 125 honest outcome_tallies 80-94 sonnet-honest.jsonl
echo "$(date -u +%T) done"
