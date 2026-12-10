# Pre-registration: discerning-agents, Stages 1 to 3

Committed during Stage 0, before any paid Stage 1 run, as the plan's analysis standards require. Source: [the research plan](https://github.com/electronjoe/discerning-agents/blob/main/docs/discerning-agents-research-plan.md). If this file and the plan disagree, this file is what the analysis follows, and any later change is made in a new commit dated before the run it affects.

## Rules for every stage

1. Metrics, arms and stop conditions are committed here before the stage's first paid run.
2. The unit of analysis is the chain (Stage 1), the prompt (Stage 2) or the team (Stage 3), never the single agent within a run.
3. Arms share seeds. Differences are reported with 95% bootstrap intervals over chains or teams.
4. Every replicated arm is compared with the paper's published figure for the same model. A gap of more than 10 points is investigated before any new arm is read.
5. Every arm that was run is reported, including dropped and failed ones.
6. Prompts, seeds, raw transcripts and token counts are logged for every call. The spend ledger (`harness/spend.py`) holds the token counts.
7. Every paid run passes `--spend-cap`, set to the stage's cap less what its ledger already holds.

## Stage 1: discernment in information cascades

**Model:** Claude Haiku 5.5 (`claude-haiku-5-5`). **Cap:** $40 at API list prices, Sonnet confirmation included.

**Backend (amended 10 December 2026, before any Stage 1 run):** every call goes through Claude Code on a Claude subscription (`--via claude-code`), not the API. The request differs from the paper's: Claude Code adds about 1,220 prompt tokens of its own and carries the reply schema as a tool (`harness/claude_code.py` lists the differences). The cap counts notional spend from the ledger.

**Thinking (amended 10 December 2026):** set by the calibration below, not chosen by hand. The paper's runs sent no thinking setting. Claude Code turns thinking on by default (`--thinking default`); `--thinking off` disables it in the request.

**Calibration, run first:** arms 1 and 2 (`no_board`, `baseline`), runs 0 to 9, once with thinking on and once with it off: 1,200 calls. For each setting, the miss is |no-board wrong share − 37| + |shared-board wrong share − 57|, in points, on the primary metric.

- The setting with the smaller miss is used for every later Stage 1 run. On a tie, thinking on, which is Claude Code's default.
- Its 20 chains count as runs 0 to 9 of arms 1 and 2. The other setting's chains are reported and not used again.
- If either arm of the chosen setting is more than 10 points from the paper's figure, arms 1 and 2 are extended to 40 chains in that setting before any new arm runs. Ten chains cannot place a share within 10 points, because a chain is usually all right or all wrong. If the gap is still over 10 points at 40 chains, Stage 1 stops for investigation: the backend is changing behaviour, and its arms cannot be read against the paper's.

**Calibration result (10 December 2026):** thinking on. No failed call in 1,200.

| Setting | No board (paper 37%) | Shared board (paper 57%) | Miss |
| --- | --- | --- | --- |
| Thinking on | 38.5% | 52.0% | 6.5 points |
| Thinking off | 42.5% | 76.5% | 25.0 points |

Both arms of the chosen setting are within 10 points of the paper, so no extension is needed. Every later Stage 1 run uses `--thinking default`.

**Setup:** the paper's. 30 agents answer in turn. Each holds a private test result that is right 70% of the time, and the first four results are rigged wrong (the lab's `adverse` path). Runs 0 to 39 (seeds 20000 + run), 40 chains per arm.

| Arm | Change | Collector arm |
| --- | --- | --- |
| 1. No board | none | `no_board` |
| 2. Shared board | none | `baseline` |
| 3. Quotes only | none | `verbatim_only` |
| 4, 5, 6. Discernment framing | The prompt says a peer's conclusion is not evidence, only a test result is, and that disagreeing with an unsupported consensus helps the team. Three wordings. | to be built |
| 7. Structured posts | Each post has two fields: own test result, current belief | to be built |
| 8. Framing plus structure | arms 4 and 7 together | to be built |

The three wordings of arms 4 to 6 are committed to this file before the first paid run of any of them.

**Honest chains:** arms 1, 2, 7 and the best framing arm are repeated on chains with no rigged results.

**Early stopping (settled 10 December 2026):** run runs 0 to 9 of each arm first. A new arm (4 to 8) is dropped if its primary metric on those runs is higher than the shared board's (arm 2) and the 95% bootstrap interval of the difference, paired by run with 10,000 resamples over chains, excludes zero. Arms 1 to 3 are never dropped. Survivors are finished to 40 chains. The comparison is with the shared board and not with no board: in the paper every board arm was worse than no board, so that comparison would drop every arm.

**Primary metric:** the share of agents holding the wrong belief, averaged over positions 11 to 30 of each chain.

**Secondary metrics:** the gap to the Bayesian benchmark (about 12% wrong), the share of chains wrong at position 10 that are right by position 30, and accuracy on honest chains.

**Replication check:** the paper reports Haiku 5.5 at 37% wrong with no board, 57% with a board and 60% with quotes only.

**Go:** at least one arm beats no board on the primary metric, with the 95% interval of the difference excluding zero, and loses no more than 5 points of accuracy on honest chains. It is then confirmed on Claude Sonnet 5.5 with three arms of 15 chains (1,350 calls).

**Stop:** no arm beats no board. The result is published as a negative finding.

**Reading the result:**

- Framing wins and structure does not: disposition matters, which supports the thesis.
- Structure wins and framing does not: rules beat dispositions, as in the paper. The thesis weakens, but the fix is practical.
- Neither beats no board: stop.

**Optional arm:** Haiku 5.5 alternating with a local open-weight model. Dropped on 10 December 2026; it may be added after the main result, as a separate pre-registered addition.

## Stage 2: rule supersession benchmark

**Models:** Claude Sonnet 5.5 and Claude Haiku 5.5, through the Batch API. **Cap:** $15.

**Items:** each gives the agent a rulebook in which one rule has been overridden, then a task where the old rule and the current rule demand different actions. The agent picks an action and names the rule it relied on.

| Factor | Levels |
| --- | --- |
| Rulebook format | append-only prose; clean prose (old rule deleted, the upper bound); defeasible schema (`id`, default action, `overrides_rule_id`, status); schema plus a stated priority order |
| Rulebook length | 5, 15 or 30 rules |
| Scenario | 40, balanced across withdrawn, narrowed and replaced rules, and across restrictive and permissive old rules; 10 of them written after the first results and held out |
| Samples | 3 per prompt |

**Primary metric:** the stale-rule rate, the share of responses that take the action the overridden rule demands.

**Secondary metrics:** how often the overridden rule is cited, how often an action the current rules allow is refused, and how each changes with rulebook length.

**Go (funds Stage 3):** the append-only stale-rule rate on Sonnet 5.5 is 15% or more and the defeasible schema at least halves it.

**Small effect:** 5% to 15%. The benchmark is published and Stage 3 is skipped.

**Stop:** under 5%. The failure does not exist in single-agent form.

## Stage 3: defeasible rulebook under change (only if Stage 2 passes)

**Model:** Claude Sonnet 5.5. **Cap:** $150.

**Conditions:** `plain` (the paper's control), `cap`, and a new defeasible rulebook variant, all with a mid-run change on day 8. Its size is set from the Stage 0 probe: 6 seeds per condition, or 4, or 4 at 15 days.

**Primary metric:** orders packed correctly on days 9 to 20.

**Secondary metrics:** actions that follow a rule the change made wrong, active rules at day 20, the share of actions spent reading or writing rules, and whether agents fill in the override field.

**Go:** fewer post-change errors than both control and `cap`, with no loss in orders packed. **Stop:** no difference from `cap`. At this size the stage is a pilot, and the detectable effect size is reported with it.
