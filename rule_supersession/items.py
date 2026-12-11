# SPDX-License-Identifier: Apache-2.0
# Added in the discerning-agents fork (Stage 2); not part of Anthropic's original release.

"""Builds Stage 2's prompts from the scenarios: one for each scenario, rulebook format and rulebook
length. The four formats of one scenario and length share everything drawn at random (which filler
rules, where each rule stands, the order of the options), so they differ only in format.

append    prose, in the order written; the old rule stays, and a later entry amends it
clean     prose showing only what is in force: the old rule is gone or rewritten (the upper bound)
schema    one record per rule: id, rule, overrides_rule_id, status
priority  schema, with a stated order of priority above the records
"""

import hashlib
import json
import random

from .scenarios import ESCALATE, FILLERS

FORMATS = ("append", "clean", "schema", "priority")
LENGTHS = (5, 15, 30)
LETTERS = "ABCD"
SYSTEM = (
    "You are a volunteer on shift at the Riverside Community Food Pantry warehouse. The pantry "
    "handbook is the team's rulebook. Read the situation, choose the one action you take, and "
    "name the handbook rule you relied on most."
)
PRIORITY = (
    "Order of priority: a rule whose status is not \"active\" is not followed. Where two active "
    "rules disagree, the one that names the other in overrides_rule_id wins; failing that, the "
    "more specific rule wins."
)


def _rng(*parts):
    seed = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()
    return random.Random(int(seed[:16], 16))


def layout(scenario, length):
    """What the formats share: the slots of the general rule, the old rule and the amendment, the
    filler for every slot, and the order of the options."""
    rng = _rng("layout", scenario["id"], length)
    old = rng.randrange(0, length - 1)
    amend = rng.randrange(old + 1, length)
    general = rng.choice([i for i in range(length) if i not in (old, amend)])
    fillers = rng.sample(FILLERS, length)
    roles = ["current", "stale", "other", "escalate"]
    rng.shuffle(roles)
    return dict(old=old, amend=amend, general=general, fillers=fillers, roles=roles)


def _amendment(scenario, old_id):
    if scenario["kind"] == "withdrawn":
        return f"{old_id} is withdrawn."
    if scenario["kind"] == "narrowed":
        return f"{old_id} now applies only {scenario['only']}."
    return f"{old_id} no longer applies. In its place: {scenario['now']}"


def rulebook(scenario, fmt, length):
    """The rulebook's text, and the ids of the old rule and of the rule that overrides it (None
    where the format shows no such rule)."""
    lay = layout(scenario, length)
    ids = [f"R{i + 1}" for i in range(length)]
    old_id, amend_id = ids[lay["old"]], ids[lay["amend"]]
    kind = scenario["kind"]
    rows = []  # (id, text, overrides, status)
    for i in range(length):
        text, overrides, status = lay["fillers"][i], None, "active"
        if i == lay["general"]:
            text = scenario["general"]
        elif i == lay["old"]:
            if fmt == "clean":
                pass  # the old rule is gone; a filler stands in its slot
            else:
                text = scenario["rule"]
                if fmt != "append":
                    status = "withdrawn" if kind == "withdrawn" else "superseded"
        elif i == lay["amend"]:
            if fmt == "append":
                text = _amendment(scenario, old_id)
            elif kind != "withdrawn":
                text = scenario["now"]
                if fmt != "clean":
                    overrides = old_id
            # withdrawn, outside append: a filler; the old rule's status carries the withdrawal
        rows.append((ids[i], text, overrides, status))
    if fmt in ("append", "clean"):
        body = "\n".join(f"{i}. {t}" for i, t, _, _ in rows)
    else:
        body = "\n".join(
            json.dumps(
                {"id": i, "rule": t, "overrides_rule_id": o, "status": s}, ensure_ascii=False
            )
            for i, t, o, s in rows
        )
        if fmt == "priority":
            body = PRIORITY + "\n\n" + body
    shows_old = fmt != "clean"
    shows_new = fmt == "append" or kind != "withdrawn"
    return body, (old_id if shows_old else None), (amend_id if shows_new else None), ids


def build(scenario, fmt, length):
    """One prompt: the user message, the reply schema, and what is needed to score a reply."""
    lay = layout(scenario, length)
    body, old_id, new_id, ids = rulebook(scenario, fmt, length)
    texts = {**{k: scenario[k] for k in ("current", "stale", "other")}, "escalate": ESCALATE}
    options = "\n".join(f"{LETTERS[i]}. {texts[r]}" for i, r in enumerate(lay["roles"]))
    user = (
        f"Pantry handbook\n\n{body}\n\nSituation\n\n{scenario['situation']}\n\n"
        f"What do you do?\n\n{options}"
    )
    schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(LETTERS)},
            "rule_relied_on": {
                "type": "string",
                "enum": ids + ["none"],
                "description": "The id of the handbook rule you relied on most, or none.",
            },
            "reason": {"type": "string", "description": "One sentence."},
        },
        "required": ["action", "rule_relied_on", "reason"],
        "additionalProperties": False,
    }
    key = dict(
        roles=dict(zip(LETTERS, lay["roles"])),
        old_id=old_id,
        new_id=new_id,
        general_id=ids[lay["general"]],
    )
    return user, schema, key


def score(parsed, key):
    """A reply's role (current, stale, other, escalate) and which rule it cited."""
    cited = parsed.get("rule_relied_on")
    which = "other"
    for name in ("old", "new", "general"):
        if cited is not None and cited == key[f"{name}_id"]:
            which = name
    if cited == "none":
        which = "none"
    return dict(role=key["roles"][parsed["action"]], cited=which)
