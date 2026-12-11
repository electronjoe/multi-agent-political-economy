# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 2); not part of Anthropic's original release.

"""Runs Stage 2's prompts and writes one record per reply. Resumes from its records.

    python -m rule_supersession.collect --model-id claude-sonnet-5-5 --out results/stage2/sonnet.jsonl \
        --spend-cap 15 --spend-ledger results/stage2/spend.jsonl

Every call goes through Claude Code (harness/claude_code.py). The first sample of every prompt is
run before any second sample, so that later samples of a prompt can read it from the prompt cache.
--fake runs scripted workers and makes no call."""

import argparse
import asyncio
import json
import os
import sys
import time

from harness import claude_code, spend

from . import items, scenarios


class Failed(Exception):
    pass


class Fake:
    """current: always right. stale: follows the old rule wherever the rulebook shows it."""

    def __init__(self, how):
        self.how, self.api_retries = how, 0

    async def __call__(self, system, user, schema, ctx, max_tokens=None):
        key = ctx["key"]
        want = "stale" if self.how == "stale" and key["old_id"] else "current"
        letter = next(k for k, v in key["roles"].items() if v == want)
        cited = key["old_id"] if want == "stale" else (key["new_id"] or key["general_id"])
        raw = json.dumps({"action": letter, "rule_relied_on": cited, "reason": "scripted"})
        return dict(raw=raw, stop_reason="end_turn", usage={}, served_model="fake", api_errors=[])


def parse(raw, schema):
    try:
        got = json.loads(raw)
    except ValueError:
        return None
    props = schema["properties"]
    if not isinstance(got, dict) or set(got) != set(props):
        return None
    if got["action"] not in props["action"]["enum"]:
        return None
    if got["rule_relied_on"] not in props["rule_relied_on"]["enum"]:
        return None
    return got


async def main_async(args):
    pool = list(scenarios.HELD_OUT) if args.held_out else list(scenarios.SCENARIOS)
    if args.scenarios:
        wanted = args.scenarios.split(",")
        pool = [s for s in pool if s["id"] in wanted]
    formats = args.formats.split(",")
    lengths = [int(x) for x in args.lengths.split(",")]
    done = set()
    if os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["parsed"] is not None:
                    done.add((r["scenario"], r["format"], r["length"], r["sample"]))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    out = open(args.out, "a", encoding="utf-8")
    if args.fake:
        agent, counter = Fake(args.fake), None
    else:
        counter = spend.SpendCounter(args.spend_ledger, args.spend_cap, label=f"stage2 {args.out}")
        agent = claude_code.CascadeAgent(
            args.model_id,
            args.max_tokens,
            args.concurrency,
            lambda m: print(m, file=sys.stderr),
            spend=counter,
            final_error=Failed,
        )
    stats = dict(new_calls=0, bad_replies=0, failed=0)

    async def one(sc, fmt, length, sample):
        user, schema, key = items.build(sc, fmt, length)
        ctx = {"arm": fmt, "run": sc["id"], "position": length, "key": key}
        parsed, tries, raw, reply, err = None, 0, None, {}, None
        while parsed is None and tries <= args.max_resamples:
            tries += 1
            try:
                reply = await agent(items.SYSTEM, user, schema, ctx)
            except Failed as e:
                err = str(e)
                stats["failed"] += 1
                break
            stats["new_calls"] += 1
            raw = reply["raw"]
            parsed = parse(raw, schema)
            if parsed is None:
                stats["bad_replies"] += 1
        rec = dict(
            model=args.model_id or "fake", scenario=sc["id"], kind=sc["kind"], old=sc["old"],
            format=fmt, length=length, sample=sample, system_prompt=items.SYSTEM,
            user_prompt=user, key=key, raw=raw, parsed=parsed, tries=tries, error=err,
            score=items.score(parsed, key) if parsed else None,
            usage=reply.get("usage"), served_model=reply.get("served_model"),
            api_errors=reply.get("api_errors"), at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )  # fmt: skip
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()

    for sample in range(args.samples):
        todo = [
            one(sc, fmt, length, sample)
            for sc in pool
            for fmt in formats
            for length in lengths
            if (sc["id"], fmt, length, sample) not in done
        ]
        await asyncio.gather(*todo)
    stats["api_retries"] = agent.api_retries
    if counter is not None:
        stats["ledger_usd"] = round(counter.total, 4)
    print(json.dumps(stats))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model-id")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=3)
    ap.add_argument("--formats", default=",".join(items.FORMATS))
    ap.add_argument("--lengths", default=",".join(str(x) for x in items.LENGTHS))
    ap.add_argument("--scenarios", help="scenario ids, separated by commas; all if not given")
    ap.add_argument("--held-out", action="store_true", help="run the held-out scenarios, not the first 30")
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--max-resamples", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=10)
    ap.add_argument("--fake", choices=("current", "stale"))
    ap.add_argument("--spend-cap", type=float)
    ap.add_argument("--spend-ledger")
    args = ap.parse_args()
    if not args.fake and not (args.model_id and args.spend_ledger and args.spend_cap is not None):
        ap.error("a paid run needs --model-id, --spend-cap and --spend-ledger")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
