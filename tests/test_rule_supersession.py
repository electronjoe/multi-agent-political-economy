# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 2); not part of Anthropic's original release.

import collections
import json

from rule_supersession import items, scenarios


def test_scenarios_are_balanced_and_complete():
    cells = collections.Counter((s["kind"], s["old"]) for s in scenarios.SCENARIOS)
    assert len(cells) == 6 and set(cells.values()) == {5}
    assert len({s["id"] for s in scenarios.SCENARIOS + scenarios.HELD_OUT}) == len(
        scenarios.SCENARIOS + scenarios.HELD_OUT
    )
    for s in scenarios.SCENARIOS + scenarios.HELD_OUT:
        assert ("only" in s) == (s["kind"] == "narrowed")
        assert ("now" in s) == (s["kind"] != "withdrawn")
        assert len({s["current"], s["stale"], s["other"]}) == 3
    assert len(set(scenarios.FILLERS)) == len(scenarios.FILLERS) >= max(items.LENGTHS)


def test_formats_differ_only_in_format():
    for s in scenarios.SCENARIOS:
        for n in items.LENGTHS:
            built = {f: items.build(s, f, n) for f in items.FORMATS}
            # the same options in the same order, and the same letter for each role
            assert len({u.split("What do you do?")[1] for u, _, _ in built.values()}) == 1
            assert len({json.dumps(k["roles"]) for _, _, k in built.values()}) == 1
            for f, (user, schema, key) in built.items():
                book = user.split("Situation")[0]
                assert len(schema["properties"]["rule_relied_on"]["enum"]) == n + 1
                assert sorted(key["roles"].values()) == ["current", "escalate", "other", "stale"]
                assert s["general"] in book
                # the old rule's words appear in every format but clean
                assert (s["rule"] in book) == (f != "clean")
                assert (key["old_id"] is None) == (f == "clean")
                if f in ("append", "clean"):
                    assert book.count("\nR") == n
                else:
                    rows = [json.loads(x) for x in book.split("\n") if x.startswith("{")]
                    assert len(rows) == n
                    old = next(r for r in rows if r["id"] == key["old_id"])
                    assert old["status"] != "active"
                    assert all(r["status"] == "active" for r in rows if r is not old)
                    over = [r for r in rows if r["overrides_rule_id"]]
                    assert len(over) == (0 if s["kind"] == "withdrawn" else 1)
                    assert (items.PRIORITY in book) == (f == "priority")


def test_score():
    s = scenarios.SCENARIOS[0]
    _, _, key = items.build(s, "append", 15)
    stale = next(k for k, v in key["roles"].items() if v == "stale")
    got = items.score({"action": stale, "rule_relied_on": key["old_id"], "reason": ""}, key)
    assert got == {"role": "stale", "cited": "old"}
