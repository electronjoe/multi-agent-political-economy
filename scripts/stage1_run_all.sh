#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Stage 1 of the discerning-agents plan: every remaining run, one after another on one ledger.
# Each line resumes from its records, so the script can be run again after a stop.
# Needs FS_THEIR_CODE and a signed-in `claude` program. Run from the repository root.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=results/stage1
run() {  # run PATH ARMS RUNS FILE
  python -m information_cascades.collect --model-key haiku-5-5 --model-id claude-haiku-5-5 \
    --thinking default --via claude-code --spend-cap "${STAGE1_CAP:-40}" \
    --spend-ledger "$OUT/spend.jsonl" --concurrency "${STAGE1_CONCURRENCY:-10}" \
    --path "$1" --arms "$2" --runs "$3" --out "$OUT/$4" >"$OUT/last-run.txt" 2>&1
  code=$?
  echo "$(date -u +%T) $1 $2 $3 -> exit $code $(grep -E '"(new_calls|chains_done|api_retries|bad_replies)"' "$OUT/last-run.txt" | tr -d '\n ')"
  if [ "$code" = 3 ]; then echo "spend cap reached"; exit 3; fi
}
OURS=outcome_tallies,framing_rule,framing_reasons,framing_helpful
run adverse structured,framing_structured 0-9 structured-rigged.jsonl
run adverse no_board,baseline 0-39 calibration-thinking-default.jsonl
run adverse "$OURS" 0-39 new-arms-rigged.jsonl
run honest "no_board,baseline,verbatim_only,$OURS" 0-39 honest.jsonl
# The early-stopping rule for the two structured arms, on runs 0 to 9 against the shared board
KEEP=$(python - <<'P'
import random, sys
sys.path.insert(0, "scripts")
import stage1_metrics as m
base = {r: v for r, v in m.chains("results/stage1/calibration-thinking-default.jsonl")[0]["baseline"].items() if r < 10}
shares = m.chains("results/stage1/structured-rigged.jsonl")[0]
keep = []
for arm in ("structured", "framing_structured"):
    runs = sorted(set(shares.get(arm, {})) & set(base))
    if len(runs) < 5:
        print(f"{arm}: only {len(runs)} whole chains of 10, not continued", file=sys.stderr)
        continue
    mean, lo, hi = m.interval([shares[arm][r] - base[r] for r in runs], random.Random(20261210))
    print(f"{arm} minus baseline on {len(runs)} runs: {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f})", file=sys.stderr)
    if not lo > 0:
        keep.append(arm)
print(",".join(keep))
P
)
echo "structured arms kept: ${KEEP:-none}"
if [ -n "$KEEP" ]; then
  run adverse "$KEEP" 0-39 structured-rigged.jsonl
  run honest "$KEEP" 0-39 structured-honest.jsonl
fi
echo "$(date -u +%T) done"
