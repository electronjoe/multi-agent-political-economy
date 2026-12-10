# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 0).

"""Tokens and dollars per call from one or more spend ledgers (harness/spend.py).

    python -m harness.spend_report LEDGER [LEDGER ...] [--by label|model] [--json]

For each group: calls, total USD, USD per call, and the mean, median, 95th percentile and maximum of
each token count per call. Prompt tokens are input + cache writes + cache reads.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from typing import Any

FIELDS = ("prompt", "in", "cache_write_5m", "cache_write_1h", "cache_read", "out")


def read(paths: list[str]) -> list[dict[str, Any]]:
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                r["prompt"] = r["in"] + r["cache_write_5m"] + r["cache_write_1h"] + r["cache_read"]
                rows.append(r)
    return rows


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    usd = [r["usd"] for r in rows]
    out: dict[str, Any] = {
        "calls": len(rows),
        "usd_total": round(sum(usd), 4),
        "usd_per_call_mean": round(statistics.mean(usd), 6),
        "usd_per_call_p95": round(pct(usd, 0.95), 6),
        "usd_per_call_max": round(max(usd), 6),
    }
    for k in FIELDS:
        xs = [r[k] for r in rows]
        out[k] = {
            "mean": round(statistics.mean(xs)),
            "median": round(statistics.median(xs)),
            "p95": pct(xs, 0.95),
            "max": max(xs),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m harness.spend_report")
    ap.add_argument("ledgers", nargs="+")
    ap.add_argument("--by", choices=("label", "model"), default="label")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in read(a.ledgers):
        groups[f"{r.get(a.by)}"].append(r)
    report = {g: summarise(rs) for g, rs in groups.items()}
    if a.json:
        print(json.dumps(report, indent=1))
        return 0
    for g, s in report.items():
        print(f"== {g}")
        print(
            f"   calls {s['calls']}, total ${s['usd_total']:.4f}, per call ${s['usd_per_call_mean']:.5f}"
            f" mean / ${s['usd_per_call_p95']:.5f} p95 / ${s['usd_per_call_max']:.5f} max"
        )
        for k in FIELDS:
            v = s[k]
            if v["max"]:
                print(f"   {k:15} mean {v['mean']:>8,} median {v['median']:>8,} p95 {v['p95']:>8,} max {v['max']:>8,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
