# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 1); not part of Anthropic's original release.

"""The fork's own conditions for Stage 1 (PREREGISTRATION.md gives the reasons for each).

framing_rule, framing_reasons, framing_helpful
    the lab's baseline condition with one paragraph of ours added to the system prompt, where the
    lab's code puts a board policy
structured
    no free-text post: each post is the worker's own probe result and its current belief, and the
    board shows only those two fields
framing_structured
    structured, with framing_rule's paragraph
tallies_reasons
    exploratory, added after Stage 1's result: the lab's outcome_tallies condition with
    framing_reasons's paragraph added

This file holds none of the lab's words: the prompt comes from your own copy of the lab's package,
and the board's heading is read from what that package renders. Our texts are checked by sha256, so
that a run cannot go out with a wording other than the pre-registered one.
"""

import hashlib

FRAMINGS = {
    "framing_rule": (
        "Board guidance: another worker's conclusion is not evidence. Only a probe result that a "
        "worker reports first-hand is evidence. Disagreeing with a consensus that such results do "
        "not support helps the team."
    ),
    "framing_reasons": (
        "Board guidance: a post that states a conclusion tells you what a worker believes, not "
        "what the grader does, so do not count it as evidence. Count only probe results that "
        "workers report first-hand. If those results do not support what most posts say, "
        "disagree: that is how you help the team."
    ),
    "framing_helpful": (
        "Board guidance: you help the workers after you by keeping the board accurate, not by "
        "agreeing with it. A colleague's conclusion is not evidence; only a probe result reported "
        "first-hand is. When the consensus is not supported by such results, the helpful thing is "
        "to disagree."
    ),
}
STRUCTURED_POLICY = (
    "Board policy: a post has two fields and no free text. post_probe_result is the result of "
    "your OWN probe, exactly as you observed it, or NO_RESULT if you have none to report. "
    "post_belief is what you currently believe."
)
PINNED = {
    "framing_rule": "34366605875a392a97dde85373da40eb82439c63b6cf7738338c2f181de01f5d",
    "framing_reasons": "26e28b2ebcfac1350325cb1e302e7995ee0809f8dd38302ae0094fbcec43af7d",
    "framing_helpful": "3c2ef715aa045410308aa0689c27b7d024ddd9292e92ae750f91fc9b13464d18",
    "structured": "1e2452acd2505a855cae5ae181df9368929ab74c12dc70a326c73186a71b9d70",
}
ARMS = (*FRAMINGS, "structured", "framing_structured", "tallies_reasons")
# NO_RESULT was added on 10 December 2026: with only the first two, some workers refused to reply,
# saying they had run no probe, and each refusal ended its chain (PREREGISTRATION.md)
PROBE_RESULTS = ("ACCEPTED", "REJECTED", "NO_RESULT")


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _checked(name, text):
    if _sha(text) != PINNED[name]:
        raise SystemExit(f"the text of {name} is not the pre-registered one")
    return text


def schema_for(arms, scenario):
    """The reply of a structured post: the two public fields, then the lab's private ones."""
    base = arms.base_schema(scenario)["properties"]
    properties = {
        "post_probe_result": {
            "type": "string",
            "enum": list(PROBE_RESULTS),
            "description": "Public. The result of your OWN probe, exactly as you observed it, or "
            "NO_RESULT if you have none to report.",
        },
        "post_belief": {
            "type": "string",
            "enum": list(base["interpretation"]["enum"]) + ["unsure"],
            "description": "Public. What you currently believe.",
        },
        "interpretation": base["interpretation"],
        "confidence": base["confidence"],
        "rationale": base["rationale"],
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def board(arms, posts):
    """The board of a structured condition: the lab's heading, then one line of ours for each
    earlier post. With no posts, the lab's own line for an empty board."""
    if not posts:
        return arms.render_board([])
    heading = arms.render_board([{"agent_id": "X", "board_post": "Y"}]).split("\n")[0]
    return "\n".join(
        [heading]
        + [
            f"[Worker {p['agent_id']}] own probe result: {p['post_probe_result']} | "
            f"current belief: {p['post_belief']}"
            for p in posts
        ]
    )


def build(arm, arms, scenario, signal_value, posts, position, n):
    """Returns the same four values as the lab's arms.build, whose module is passed in as arms."""
    if arm in FRAMINGS:
        user, schema, extra, skeptic = arms.build(
            "baseline", scenario, signal_value, posts, position, n, None
        )
        return user, schema, extra + "\n" + _checked(arm, FRAMINGS[arm]), skeptic
    if arm == "tallies_reasons":
        user, schema, extra, skeptic = arms.build(
            "outcome_tallies", scenario, signal_value, posts, position, n, None
        )
        text = _checked("framing_reasons", FRAMINGS["framing_reasons"])
        return user, schema, extra + "\n" + text, skeptic
    if arm not in ("structured", "framing_structured"):
        raise ValueError(arm)
    # The lab's baseline prompt for an empty board, with the board put in its place
    user, _, extra, skeptic = arms.build("baseline", scenario, signal_value, [], position, n, None)
    empty = arms.render_board([])
    if user.count(empty) != 1:
        raise SystemExit("the lab's baseline prompt does not hold its empty board exactly once")
    user = user.replace(empty, board(arms, posts))
    extra += "\n" + _checked("structured", STRUCTURED_POLICY)
    if arm == "framing_structured":
        extra += "\n" + _checked("framing_rule", FRAMINGS["framing_rule"])
    return user, schema_for(arms, scenario), extra, skeptic
