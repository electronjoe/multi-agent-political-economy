#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Stage 2 of the discerning-agents plan, in the order it was run: the cost check, the first 30
# scenarios, then the 10 held-out ones. Each line resumes from its records.
# Needs a signed-in `claude` program. Run from the repository root.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=results/stage2
run() {  # run MODEL then any further options of the collector
  model=$1; shift
  python -m rule_supersession.collect --model-id "claude-$model-5-5" --out "$OUT/$model.jsonl" \
    --spend-cap "${STAGE2_CAP:-15}" --spend-ledger "$OUT/spend.jsonl" "$@" 2>&1 | tail -1
}
for m in sonnet haiku; do run "$m" --samples 1 --scenarios sign_off,substitutes --concurrency 6; done
for m in sonnet haiku; do run "$m" --concurrency 8; done
for m in sonnet haiku; do run "$m" --held-out --concurrency 8; done
