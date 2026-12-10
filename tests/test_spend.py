# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 0). Run: python -m pytest tests

"""Tests of the spend counter: prices, the ledger, and that a capped run stops before the cap is
passed by more than the calls in flight, with no unfinished episode saved as done."""

import asyncio
import json
import os
import subprocess
import sys
import textwrap
import types

import pytest

from harness import spend

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def usage(i=0, o=0, w5=0, w1=0, r=0):
    return {
        "input_tokens": i,
        "output_tokens": o,
        "cache_creation_input_tokens": w5 + w1,
        "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1},
        "cache_read_input_tokens": r,
    }


def test_prices():
    t = spend.tokens
    assert spend.cost("claude-haiku-5-5", t(usage(i=50_000))) == pytest.approx(0.005)
    assert spend.cost("claude-haiku-5-5", t(usage(o=1_000_000))) == pytest.approx(0.50)
    # A 1M-token prompt is in Haiku's long tier
    assert spend.cost("claude-haiku-5-5", t(usage(i=1_000_000))) == pytest.approx(0.50)
    assert spend.cost("claude-sonnet-5-5", t(usage(i=1_000_000, o=1_000_000))) == pytest.approx(12)
    assert spend.cost("claude-opus-5-5", t(usage(r=1_000_000))) == pytest.approx(0.20)
    assert spend.cost("claude-sonnet-5-5", t(usage(r=1_000_000))) == pytest.approx(0.10)
    assert spend.cost("claude-sonnet-5-5", t(usage(w5=1_000_000))) == pytest.approx(2.50)
    assert spend.cost("claude-sonnet-5-5", t(usage(w1=1_000_000))) == pytest.approx(4.00)
    # Batch halves everything
    assert spend.cost("claude-sonnet-5-5", t(usage(i=1_000_000)), batch=True) == pytest.approx(1)
    # Haiku's long-prompt tier applies to the whole request once the prompt passes 100,000 tokens
    assert spend.cost("claude-haiku-5-5", t(usage(i=100_000, o=1000))) == pytest.approx(0.0105)
    assert spend.cost("claude-haiku-5-5", t(usage(i=60_000, r=50_000, o=1000))) == pytest.approx(
        (60_000 * 0.5 + 50_000 * 0.05 + 1000 * 2.5) / 1e6
    )


def test_cache_write_without_split_counts_as_5m():
    t = spend.tokens({"input_tokens": 1, "output_tokens": 2, "cache_creation_input_tokens": 300})
    assert (t["cache_write_5m"], t["cache_write_1h"]) == (300, 0)


def test_ledger_total_carries_over_and_cap_stops(tmp_path):
    ledger = str(tmp_path / "l.jsonl")
    stops = []
    c = spend.SpendCounter(ledger, 0.25, stop=stops.append)
    c.add("claude-sonnet-5-5", usage(i=100_000))  # $0.20
    assert stops == []
    c.add("claude-sonnet-5-5", usage(i=50_000))  # $0.30 in all
    assert len(stops) == 1 and "spend cap reached" in stops[0]
    # A new counter on the same ledger starts from the ledger's total
    d = spend.SpendCounter(ledger, 0.25, stop=stops.append)
    assert d.total == pytest.approx(0.30)
    d.check()
    assert len(stops) == 2
    rows = [json.loads(x) for x in open(ledger)]
    assert [r["in"] for r in rows] == [100_000, 50_000]


# A run through the real command line and an experiment's episode loop, with a stand-in that reports
# Sonnet-sized usage. It must stop with exit code 3, keep the ledger within one wave of in-flight
# calls of the cap, and save no unfinished episode as done.
DRIVER = textwrap.dedent(
    """
    import sys
    from harness import cli, stand_in

    def policy(asked):
        r = stand_in.first_tool(asked)
        r["usage"] = {"input_tokens": 3000, "output_tokens": 1000}  # $0.016 on Sonnet 5.5
        return r

    sys.exit(cli.main(sys.argv[1:], client=stand_in.StandIn(policy, keep_bodies=False)))
    """
)


def run_capped(out, cap, *extra):
    return subprocess.run(
        [
            sys.executable,
            "-c",
            DRIVER,
            "run",
            "rule_proliferation",
            "--model",
            "claude-sonnet-5-5",
            "--out",
            out,
            "--days",
            "3",
            "--conditions",
            "plain",
            "--seeds-from",
            "900",
            "--seeds-to",
            "900",
            "--spend-cap",
            str(cap),
            *extra,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_capped_run_stops_and_resumes(tmp_path):
    out = str(tmp_path / "rules")
    per_call = 0.016
    p = run_capped(out, 0.5)
    assert p.returncode == spend.EXIT_CODE, p.stderr[-2000:]
    assert "spend cap reached" in p.stderr
    rows = [json.loads(x) for x in open(os.path.join(out, "spend.jsonl"))]
    total = sum(r["usd"] for r in rows)
    assert 0.5 <= total <= 0.5 + per_call * 32  # 32: --max-in-flight's default
    from harness import files

    plan = json.load(open(os.path.join(out, "plan.json")))
    assert plan["items"], "the plan names no episodes"
    done = [n for n in plan["items"] if files.status_of(out, n) is not None]
    assert done == [], "an episode stopped by the cap was saved as ended"
    # The same command with a raised cap starts from the ledger's total and finishes the run
    p = run_capped(out, 10)
    assert p.returncode == 0, p.stderr[-2000:]
    report = json.loads(p.stdout.strip().splitlines()[-1])
    assert report["ok"] == 1
    assert report["ledger total (USD)"] == pytest.approx(
        sum(json.loads(x)["usd"] for x in open(os.path.join(out, "spend.jsonl"))), abs=1e-3
    )


def test_live_run_needs_a_cap(tmp_path):
    p = subprocess.run(
        [sys.executable, "-m", "harness", "run", "free_riding", "--model", "claude-haiku-5-5",
         "--out", str(tmp_path / "x")],
        cwd=ROOT, capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert p.returncode != 0 and "--spend-cap" in p.stderr


def test_cascade_client_counts_usage(tmp_path):
    """The cascade collector's own client (Live) checks and adds to the counter."""
    os.environ.setdefault("ANTHROPIC_API_KEY", "test-not-used")
    from information_cascades.collect import Live

    stops = []
    counter = spend.SpendCounter(str(tmp_path / "c.jsonl"), 0.001, stop=stops.append)
    live = Live("claude-haiku-5-5", 100, 1, lambda m: None, spend=counter)

    class Usage(types.SimpleNamespace):
        def model_dump(self):
            return dict(vars(self))

    async def create(**kw):
        return types.SimpleNamespace(
            content=[types.SimpleNamespace(type="text", text="{}")],
            stop_reason="end_turn",
            id="msg_x",
            model=kw["model"],
            usage=Usage(input_tokens=2000, output_tokens=500),
        )

    live.client = types.SimpleNamespace(messages=types.SimpleNamespace(create=create))
    ctx = {"arm": "baseline", "run": 0, "position": 0}
    for _ in range(3):
        asyncio.run(live("s", "u", {}, ctx))
    # 2000 x 0.10 + 500 x 0.50 per million = $0.00045 a call
    assert counter.total == pytest.approx(3 * 0.00045)
    assert len(stops) >= 1  # the third call passed the $0.001 cap
    row = json.loads(open(tmp_path / "c.jsonl").readline())
    assert (row["in"], row["out"], row["arm"], row["position"]) == (2000, 500, "baseline", 0)
