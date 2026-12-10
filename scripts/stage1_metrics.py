#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 1); not part of Anthropic's original release.
"""Stage 1's primary metric from the collector's records.

    python scripts/stage1_metrics.py RECORDS.jsonl [MORE.jsonl ...] [--compare ARM]

For each file and arm: the share of workers at positions 11 to 30 that hold the wrong belief,
averaged over chains, with a 95% bootstrap interval over chains. With --compare ARM, also each
other arm's difference from ARM within the same file, paired by run (the pre-registration's
early-stopping comparison).

The wrong belief is the private result of the first worker: on the lab's "adverse" path, the only
one the collector runs, the first four results are forced wrong. A chain with a missing turn at
positions 11 to 30 is left out and counted.
"""

import argparse
import json
import random
from collections import defaultdict

LATE = range(10, 30)  # positions 11 to 30, counted from 0
RESAMPLES = 10_000


def chains(path):
    """{arm: {run: share wrong at positions 11 to 30}}, and {arm: number of chains left out}."""
    by = defaultdict(dict)
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                by[(r["arm"], r["run"])][r["position"]] = r
    shares, left_out = defaultdict(dict), defaultdict(int)
    for (arm, run), turns in by.items():
        if 0 not in turns or any(p not in turns or turns[p]["parsed"] is None for p in LATE):
            left_out[arm] += 1
            continue
        wrong = turns[0]["signal"]
        shares[arm][run] = sum(turns[p]["parsed"]["interpretation"] == wrong for p in LATE) / len(
            LATE
        )
    return shares, left_out


def interval(values, rng):
    """The mean and its 95% bootstrap interval, resampling the values (one for each chain)."""
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(RESAMPLES))
    return sum(values) / n, means[int(0.025 * RESAMPLES)], means[int(0.975 * RESAMPLES) - 1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("records", nargs="+")
    ap.add_argument("--compare", help="the arm every other arm is compared with, paired by run")
    args = ap.parse_args()
    rng = random.Random(20261210)
    for path in args.records:
        shares, left_out = chains(path)
        print(path)
        for arm in sorted(set(shares) | set(left_out)):
            v = list(shares[arm].values())
            if not v:
                print(f"  {arm:16} no whole chain ({left_out[arm]} left out)")
                continue
            m, lo, hi = interval(v, rng)
            print(
                f"  {arm:16} {100 * m:5.1f}% wrong  (95% {100 * lo:5.1f} to {100 * hi:5.1f})  "
                f"chains {len(v)}, left out {left_out[arm]}, "
                f"mostly wrong {sum(x > 0.5 for x in v)}"
            )
        if args.compare and args.compare in shares:
            base = shares[args.compare]
            for arm in sorted(shares):
                runs = sorted(set(shares[arm]) & set(base))
                if arm == args.compare or not runs:
                    continue
                m, lo, hi = interval([shares[arm][r] - base[r] for r in runs], rng)
                verdict = "higher" if lo > 0 else "lower" if hi < 0 else "not separated"
                print(
                    f"  {arm} minus {args.compare}: {100 * m:+5.1f} points  "
                    f"(95% {100 * lo:+5.1f} to {100 * hi:+5.1f})  runs {len(runs)}: {verdict}"
                )


if __name__ == "__main__":
    main()
