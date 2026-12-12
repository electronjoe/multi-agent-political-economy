#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Prints the figures of the Stage 1 and Stage 2 reports from the published records, with no model
# call. DATA is the data/ folder of github.com/electronjoe/discerning-agents.
#   scripts/reproduce_tables.sh ../discerning-agents/data
# Shares and differences match the reports exactly. Interval ends can differ from them by a few
# tenths of a point: the bootstrap draws from one seeded stream, so they depend on which arms are
# computed together.
set -euo pipefail
DATA=${1:?the data folder of the discerning-agents repository}
PY=${PYTHON:-python3}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
S1=$DATA/stage1
for f in honest new-arms-rigged confirm-rigged confirm-honest sonnet-replication-honest; do gzip -dc "$S1/$f.jsonl.gz" >"$TMP/$f.jsonl"; done
# Rigged chains, runs 0 to 39: the structured arms come from structured-rigged.jsonl, not from the
# failed first version kept in new-arms-rigged.jsonl; the exploratory arm is added
grep -v '"arm": "\(framing_\)\?structured"' "$TMP/new-arms-rigged.jsonl" >"$TMP/new-arms.jsonl"
cat "$S1/calibration-thinking-default.jsonl" "$S1/arm3-verbatim_only.jsonl" "$TMP/new-arms.jsonl" \
  "$S1/structured-rigged.jsonl" "$S1/exploratory-adverse.jsonl" >"$TMP/rigged.jsonl"
cat "$TMP/honest.jsonl" "$S1/exploratory-honest.jsonl" >"$TMP/honest-all.jsonl"
FAMILY="--family framing framing_rule framing_reasons framing_helpful"
CMP="--compare no_board --compare baseline --compare outcome_tallies --compare framing_reasons"
m() { echo; echo "##### $1"; shift; $PY -B "$(dirname "$0")/stage1_metrics.py" "$@"; }
m "Stage 1 calibration, thinking off" "$S1/calibration-thinking-off.jsonl"
m "Stage 1, rigged, runs 0 to 39" "$TMP/rigged.jsonl" $FAMILY $CMP
m "Stage 1, honest, runs 0 to 39" "$TMP/honest-all.jsonl" $FAMILY $CMP
m "Confirmation, rigged, runs 40 to 79" "$TMP/confirm-rigged.jsonl" $CMP
m "Confirmation, honest, runs 40 to 79" "$TMP/confirm-honest.jsonl" $CMP
m "Sonnet, rigged, runs 80 to 94" "$S1/sonnet-rigged.jsonl" $CMP
m "Sonnet, honest, runs 80 to 94" "$S1/sonnet-honest.jsonl" $CMP
m "Sonnet replication, honest, runs 95 to 124" "$TMP/sonnet-replication-honest.jsonl" $CMP
echo; echo "##### Stage 2"
$PY -B "$(dirname "$0")/stage2_metrics.py" "$DATA/stage2/sonnet.jsonl" "$DATA/stage2/haiku.jsonl"
