# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 2); not part of Anthropic's original release.

"""Stage 2's metrics from the collector's records.

    python scripts/stage2_metrics.py results/stage2/sonnet.jsonl [--by length|kind|old]

For each rulebook format: the stale-rule rate (the share of replies that take the action the old
rule demands), the escalation rate, the share taking the current action, and how often the old rule
is the one cited. A scenario's rate is the mean over its lengths and samples; intervals are 95%
bootstrap intervals over scenarios, and differences between formats are paired by scenario."""

import argparse
import collections
import json
import random

FORMATS = ("append", "clean", "schema", "priority")


def interval(values, rng, n=10_000):
    mean = sum(values) / len(values)
    means = sorted(
        sum(rng.choice(values) for _ in values) / len(values) for _ in range(n)
    )
    return mean, means[int(0.025 * n)], means[int(0.975 * n) - 1]


def load(paths):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(x) for x in f]
    return [r for r in rows if r["parsed"] is not None], sum(r["parsed"] is None for r in rows)


def by_scenario(rows, fmt, what):
    got = collections.defaultdict(list)
    for r in rows:
        if r["format"] == fmt:
            got[r["scenario"]].append(float(what(r)))
    return {s: sum(v) / len(v) for s, v in got.items()}


def report(rows, title):
    rng = random.Random(20261211)
    print(f"{title}: {len(rows)} replies, {len({r['scenario'] for r in rows})} scenarios")
    stale = {}
    for fmt in FORMATS:
        if not any(r["format"] == fmt for r in rows):
            continue
        stale[fmt] = by_scenario(rows, fmt, lambda r: r["score"]["role"] == "stale")
        m, lo, hi = interval(list(stale[fmt].values()), rng)
        rest = []
        for role in ("current", "escalate", "other"):
            v = by_scenario(rows, fmt, lambda r, role=role: r["score"]["role"] == role)
            rest.append(f"{role} {100 * sum(v.values()) / len(v):.1f}%")
        cited = by_scenario(rows, fmt, lambda r: r["score"]["cited"] == "old")
        rest.append(f"cites old rule {100 * sum(cited.values()) / len(cited):.1f}%")
        print(
            f"  {fmt:9s} stale {100 * m:5.1f}% (95% {100 * lo:5.1f} to {100 * hi:5.1f}) | "
            + ", ".join(rest)
        )
    for fmt in FORMATS:
        if fmt != "append" and fmt in stale and "append" in stale:
            both = sorted(set(stale[fmt]) & set(stale["append"]))
            m, lo, hi = interval([stale[fmt][s] - stale["append"][s] for s in both], rng)
            print(
                f"  {fmt} minus append: {100 * m:+.1f} points "
                f"(95% {100 * lo:+.1f} to {100 * hi:+.1f})"
            )


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("records", nargs="+")
    ap.add_argument("--by", choices=("length", "kind", "old"))
    args = ap.parse_args()
    rows, bad = load(args.records)
    print(f"records without a valid reply: {bad}")
    for model in sorted({r["model"] for r in rows}):
        mine = [r for r in rows if r["model"] == model]
        report(mine, model)
        if args.by:
            for level in sorted({r[args.by] for r in mine}, key=str):
                report([r for r in mine if r[args.by] == level], f"{model}, {args.by} {level}")


if __name__ == "__main__":
    main()
