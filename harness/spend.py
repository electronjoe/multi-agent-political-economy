# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 0); not part of Anthropic's original release.

"""A spend counter: prices each reply from its usage block, logs tokens and dollars for every call to
a ledger, and stops the whole process once the ledger's total reaches a cap.

Why the process stops, and not one request: the experiment loops treat a failed request as a lost
seat (rounds.py) or an absence (look_ins.py), so an exception raised here would let episodes finish
with missing assistants and be saved as results. Stopping the process leaves every unfinished
episode unwritten, so the same command, given a higher cap, plays them again.

The ledger is a JSON-lines file. Its total is read when the counter starts, so one ledger shared by
several runs enforces one cap across all of them (a stage cap). Give each process its own ledger, or
run them one after another: two processes appending to one ledger at once do not see each other's
spending.

Overshoot: calls already in flight when the cap is reached are billed but not logged. The most the
cap can be exceeded by is about (calls in flight) x (the cost of one call).
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Any

EXIT_CODE = 3  # the process's exit status when the cap stops it


@dataclass(frozen=True)
class Price:
    """USD per million tokens. Cache writes and reads are priced as multiples of the input price
    for the prompt's tier."""

    input: float
    output: float
    cache_read_ratio: float  # cache read price / input price
    # Prompts (input + cache writes + cache reads) above this many tokens are billed at the long
    # prices instead; None if the model has one price for every length
    long_above: int | None = None
    long_input: float = 0.0
    long_output: float = 0.0


# Claude API list prices, read 10 December 2026 (platform.claude.com/docs/en/about-claude/pricing).
# Cache writes cost 1.25x input for the 5-minute duration and 2x for 1 hour, on every model. Cache
# reads cost 0.05x input on Sonnet 5.5 and Opus 5.5; 0.1x is assumed for Haiku 5.5, whose cache read
# price was not listed separately. The Batch API halves every rate.
PRICES: dict[str, Price] = {
    "claude-haiku-5-5": Price(0.10, 0.50, 0.10, long_above=100_000, long_input=0.50, long_output=2.50),
    "claude-sonnet-5-5": Price(2.00, 10.00, 0.05),
    "claude-opus-5-5": Price(4.00, 20.00, 0.05),
}
WRITE_5M, WRITE_1H = 1.25, 2.0


def tokens(usage: dict[str, Any]) -> dict[str, int]:
    """The usage block's token counts, with the cache writes split by duration. A write with no
    split is counted as 5-minute, the API's default."""
    usage = usage or {}
    written = usage.get("cache_creation_input_tokens") or 0
    split = usage.get("cache_creation") or {}
    w1h = split.get("ephemeral_1h_input_tokens") or 0
    w5m = split.get("ephemeral_5m_input_tokens")
    if w5m is None:
        w5m = written - w1h
    return {
        "in": usage.get("input_tokens") or 0,
        "out": usage.get("output_tokens") or 0,  # thinking included
        "cache_write_5m": w5m,
        "cache_write_1h": w1h,
        "cache_read": usage.get("cache_read_input_tokens") or 0,
    }


def cost(model: str, t: dict[str, int], batch: bool = False) -> float:
    """USD for one reply's token counts (from tokens())."""
    p = PRICES[model]
    prompt = t["in"] + t["cache_write_5m"] + t["cache_write_1h"] + t["cache_read"]
    i, o = p.input, p.output
    if p.long_above is not None and prompt > p.long_above:
        i, o = p.long_input, p.long_output
    usd = (
        t["in"] * i
        + t["out"] * o
        + t["cache_write_5m"] * i * WRITE_5M
        + t["cache_write_1h"] * i * WRITE_1H
        + t["cache_read"] * i * p.cache_read_ratio
    ) / 1e6
    return usd / 2 if batch else usd


def known(model: str) -> bool:
    return model in PRICES


class SpendCounter:
    def __init__(
        self, ledger: str, cap_usd: float, label: str = "", batch: bool = False, stop: Any = None
    ) -> None:
        """ledger: the JSON-lines file to add to. cap_usd: the total, over everything the ledger
        already holds and this run adds, at which the process stops. stop: called with a message in
        place of the default exit (for tests)."""
        if cap_usd is None or cap_usd < 0:
            raise ValueError("a spend cap of 0 dollars or more is needed")
        self.ledger, self.cap, self.label, self.batch = ledger, float(cap_usd), label, batch
        self._stop = stop
        self.before = 0.0  # spent by earlier runs on the same ledger
        if os.path.exists(ledger):
            with open(ledger, encoding="utf-8") as f:
                for line in f:
                    try:
                        self.before += float(json.loads(line).get("usd") or 0)
                    except (ValueError, AttributeError):
                        continue  # a line cut off by a hard stop
        self.spent = 0.0  # added by this run
        self.calls = 0
        d = os.path.dirname(os.path.abspath(ledger))
        os.makedirs(d, exist_ok=True)

    @property
    def total(self) -> float:
        return self.before + self.spent

    def check(self) -> None:
        """Before a request: stops the process if the cap has been reached."""
        if self.total >= self.cap:
            self.stop(
                f"spend cap reached: ${self.total:.4f} of ${self.cap:.2f} "
                f"(ledger {self.ledger}); no further requests are sent"
            )

    def add(self, model: str, usage: dict[str, Any], meta: dict[str, Any] | None = None) -> float:
        """After a reply: logs its tokens and price, and stops the process if the cap is now
        reached. Returns the reply's price in USD."""
        t = tokens(usage)
        usd = cost(model, t, self.batch)
        self.spent += usd
        self.calls += 1
        row = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "label": self.label,
            "model": model,
            "batch": self.batch,
            **(meta or {}),
            **t,
            "usd": round(usd, 8),
            "total_usd": round(self.total, 6),
        }
        with open(self.ledger, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        self.check()
        return usd

    def stop(self, message: str) -> None:
        if self._stop is not None:
            self._stop(message)
            return
        print("STOPPED: " + message, file=sys.stderr, flush=True)
        sys.stdout.flush()
        os._exit(EXIT_CODE)  # not an exception: the experiment loops would catch it (see above)
