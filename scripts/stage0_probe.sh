#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Stage 0, step 5 of the discerning-agents plan: measure real tokens per call on Claude Haiku 5.5.
#   1. two cascade chains, baseline arm (60 calls)
#   2. one three-day rulebook team, plain condition, trial seed 900 (about 135 agent actions)
# Both write to one ledger held to the Stage 0 cap of $2. Needs FS_THEIR_CODE (the swarm-cascades
# code/ folder at commit 60f6287) and either API credentials (ANTHROPIC_API_KEY or an `ant auth
# login` profile) or, with STAGE0_VIA=claude-code, a signed-in `claude` program: the calls then
# draw on its Claude subscription, and the cap counts what they would cost at API list prices.
# Run from the repository root with the virtualenv active.
set -euo pipefail
CAP="${STAGE0_CAP:-2}"
VIA="${STAGE0_VIA:-api}"
OUT="${STAGE0_OUT:-results/stage0/probe}"
MODEL=claude-haiku-5-5
LEDGER="$OUT/spend.jsonl"
mkdir -p "$OUT"
: "${FS_THEIR_CODE:?set FS_THEIR_CODE to the swarm-cascades code/ folder}"

python -m information_cascades.collect --model-key haiku-5-5 --model-id "$MODEL" \
  --thinking default --arms baseline --runs 0-1 --via "$VIA" \
  --out "$OUT/cascades.jsonl" --spend-cap "$CAP" --spend-ledger "$LEDGER" --concurrency 2

python -m harness run rule_proliferation --model "$MODEL" --out "$OUT/rules" \
  --conditions plain --seeds-from 900 --seeds-to 900 --days 3 --via "$VIA" \
  --spend-cap "$CAP" --spend-ledger "$LEDGER" --max-in-flight 5

python -m harness.spend_report "$LEDGER"
