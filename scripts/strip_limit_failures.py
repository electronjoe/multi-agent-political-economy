#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Moves usage-limit failures out of a cascade records file so that a resumed run sends them again.

The collector keeps a final failure final. That is right for a model reply that could not be used,
and wrong for a call the subscription refused before any model saw it. A record is moved only if it
has no reply at all (parsed, raw_completion and usage are null) and every failed sample is the
subscription's usage-limit message. Moved records are appended to FILE.limit-failures.jsonl, never
deleted. Prints the number moved. PREREGISTRATION.md (12 December 2026) records the rule.
"""
import json
import os
import sys


def is_limit_failure(r):
    samples = r.get("failed_samples") or []
    return (
        r.get("parsed") is None
        and r.get("raw_completion") is None
        and r.get("usage") is None
        and bool(samples)
        and all("limit" in (s.get("detail") or "").lower() for s in samples)
    )


def main(path):
    if not os.path.exists(path):
        print(0)
        return
    keep, moved = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.endswith("\n"):
                continue  # a partial last line: the collector trims it
            (moved if is_limit_failure(json.loads(line)) else keep).append(line)
    if moved:
        with open(path + ".limit-failures.jsonl", "a", encoding="utf-8") as f:
            f.writelines(moved)
        tmp = path + ".part"
        with open(tmp, "w", encoding="utf-8") as f:
            f.writelines(keep)
        os.replace(tmp, path)
    print(len(moved))


if __name__ == "__main__":
    main(sys.argv[1])
