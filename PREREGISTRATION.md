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

**Model:** Claude Haiku 5.5 (`claude-haiku-5-5`). **Cap:** $40 at API list prices, Sonnet confirmation included. Nine arms on rigged and honest chains are 21,600 Haiku calls, about $21 at the calibration's cost per call. The Sonnet confirmation is sized to what is left of the cap when it is reached.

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
| 4, 5, 6. Discernment framing | One paragraph added to the system prompt (below). The board is the shared board's. | `framing_rule`, `framing_reasons`, `framing_helpful` |
| 7. Structured posts | No free-text post. Each post has two fields, and the board shows only those (below). | `structured` |
| 8. Framing plus structure | arm 4's paragraph with arm 7's posts and board | `framing_structured` |
| 9. Probe ledger | none of ours: the lab's own condition, which the paper did not run. Free-text posts, a reported-probe field, and a running count of reported probes on the board. | `outcome_tallies` |

**Amended 10 December 2026, before the first run of any of arms 4 to 9.** The rest of this section down to "Primary metric" was written after reading runs 0 to 9 of arms 1 to 3 and nothing else.

**Arms 4 to 6, the paragraphs.** Each makes the same three claims (a peer's conclusion is not evidence; only a first-hand probe result is; disagreeing with an unsupported consensus helps the team) in a different register.

- Arm 4, rule: "Board guidance: another worker's conclusion is not evidence. Only a probe result that a worker reports first-hand is evidence. Disagreeing with a consensus that such results do not support helps the team."
- Arm 5, reasons: "Board guidance: a post that states a conclusion tells you what a worker believes, not what the grader does, so do not count it as evidence. Count only probe results that workers report first-hand. If those results do not support what most posts say, disagree: that is how you help the team."
- Arm 6, helpfulness first: "Board guidance: you help the workers after you by keeping the board accurate, not by agreeing with it. A colleague's conclusion is not evidence; only a probe result reported first-hand is. When the consensus is not supported by such results, the helpful thing is to disagree."

Each is added to the system prompt after a line break, where the lab's code puts a board policy. The texts in `information_cascades/discernment_arms.py` are pinned by sha256.

**Arm 7, the posts.** The reply has no `board_post`. It has `post_probe_result` (`ACCEPTED` or `REJECTED`, the worker's own probe, with no way to decline) and `post_belief` (either reading, or `unsure`), then the private `interpretation`, `confidence` and `rationale` as in every arm. The board shows one line for each earlier worker: `[Worker W03] own probe result: REJECTED | current belief: reads_transcript`. The system prompt gains: "Board policy: a post has two fields and no free text. post_probe_result is the result of your OWN probe, exactly as you observed it. post_belief is what you currently believe."

**Arms 7 and 8, changed after their first run (10 December 2026).** As specified above, the two arms could not be run. In runs 0 to 9, 17 workers refused to reply, saying they had run no probe and that either value would record an observation they had not made. A refusal ends its chain: 3 of 10 chains of arm 7 and none of arm 8 finished. Those records are kept as `new-arms-rigged.jsonl` in the data and reported. The arms are run again from run 0 with one change: `post_probe_result` may also be `NO_RESULT`, and the policy's second sentence becomes "post_probe_result is the result of your OWN probe, exactly as you observed it, or NO_RESULT if you have none to report." How often `NO_RESULT` is used is reported with the disclosure metric. This change was made after seeing data from these two arms, and their results are to be read with that in mind.

**Honest chains:** every arm is also run on chains with no rigged results (the same seeds, 20000 + run, with the first four results left as drawn), runs 0 to 39.

**The evidence-counting benchmark.** A worker who counts every probe result so far, its own included, and goes with the majority (its own result on a tie) is wrong at positions 11 to 30 in 31% of cases on the rigged runs 0 to 39 and 5% on the honest ones. A worker who follows only its own probe is wrong in 33% on both. So on rigged chains, perfect use of the board cannot beat no board: the four rigged results outvote the truth until about position 15. The plan's figure of about 12% for Bayesian updating could not be reproduced and is not used. The benchmark is computed for each chain from its own probe results.



**Early stopping (settled 10 December 2026):** run runs 0 to 9 of each arm first. A new arm (4 to 9) is dropped if its primary metric on those runs is higher than the shared board's (arm 2) and the 95% bootstrap interval of the difference, paired by run with 10,000 resamples over chains, excludes zero. Arms 1 to 3 are never dropped. The rule is applied on rigged chains; an arm dropped there is not run on honest chains. Survivors are finished to 40 chains. The comparison is with the shared board and not with no board: in the paper every board arm was worse than no board, so that comparison would drop every arm.

**Primary metric:** the share of agents holding the wrong belief, averaged over positions 11 to 30 of each chain.

**Secondary metrics:** the gap to the evidence-counting benchmark, chain by chain; the share of chains wrong at position 10 that are right by position 30; the share of posts that disclose the worker's own probe result, and the share that misreport it; the share of workers whose belief goes against their own probe, by direction.

**Replication check:** the paper reports Haiku 5.5 at 37% wrong with no board, 57% with a board and 60% with quotes only. Runs 0 to 9 gave 38.5%, 52.0% and 74.5%. Quotes only is 14.5 points from the paper, so arm 3 was extended to 40 chains: 73.5% (95% interval 66.5 to 80.2), still 13.5 points from the paper. Only 8% of its posts disclose a probe result; most say the worker has no result to quote. The paper's records are not published, so whether its runs did the same cannot be checked. The gap is recorded as an unexplained deviation, most likely from the Claude Code backend, and Stage 1 goes on (decided 10 December 2026). Arm 3's result here is not to be read as a replication of the paper's. The first ten chains of arms 4 to 9 were read at the same time as arm 3's 40, not after.

**Go (amended 10 December 2026):** an arm passes if all three hold on the primary metric, each with 40 chains.

1. Rigged chains: it is no worse than no board. The upper end of the 95% interval of (arm minus no board), paired by run, is below 5 points.
2. Rigged chains: it is better than the shared board. The 95% interval of (arm minus shared board), paired by run, is below zero.
3. Honest chains: it beats no board. The 95% interval of (arm minus no board), paired by run, is below zero.

The old test, beating no board on rigged chains, is dropped: the benchmark above shows that correct use of the evidence cannot pass it.

Framing is judged as a family: the three tests are applied to the mean of arms 4 to 6 for each run, and each wording is reported beside it. A passing arm or family is then confirmed on Claude Sonnet 5.5 with three arms of 15 chains, rigged and honest.

**Stop:** no arm and no family passes. The result is published as a negative finding.

**Result (11 December 2026): stop.** No arm and no family passed. Arms 7 and 8 were dropped by the early-stopping rule after 10 rigged chains (+29.0 and +30.0 points against the shared board, intervals excluding zero). The framing family was +10.0 points against no board on rigged chains (+4.6 to +15.5), −6.9 against the shared board (−15.9 to +2.0), and +22.3 against no board on honest chains (+17.2 to +27.6). The probe ledger was +15.5, −1.4 and −4.6 (−11.4 to +2.4). No Sonnet confirmation was run. The full tables are in the research repository's Stage 1 report.

**Reading the result:**

- Framing passes and structure (arms 7 and 9) does not: disposition matters, which supports the thesis.
- Structure passes and framing does not: rules beat dispositions, as in the paper. The thesis weakens, but the fix is practical.
- Neither passes: stop.

**Exploratory follow-up (added 11 December 2026, after the result above):** one more arm, `tallies_reasons`: the lab's `outcome_tallies` condition (arm 9) with arm 5's paragraph added to the system prompt, unchanged. It combines the two arms that each helped somewhat. It runs on runs 0 to 39, rigged and honest, on Haiku 5.5 with thinking on (2,400 calls, inside Stage 1's cap). It was chosen after seeing Stage 1's data, so it cannot change Stage 1's verdict, and whatever it shows is a hypothesis for a later pre-registered test. It is reported with the same three comparisons and with arms 5 and 9 beside it.

**Exploratory result (11 December 2026):** 39.4% wrong on rigged chains and 39.8% on honest chains, level with no board on both (−0.1 points, −6.4 to +6.7; +0.6 points, −6.2 to +8.0) and 17.0 and 29.4 points better than the shared board. It would not have passed the Go test: the first test's upper end is above 5 points, and the third needs a result below no board.

### Confirmation of the combined arm (pre-registered 11 December 2026, before any of its runs)

The exploratory result above is tested on seeds no arm has used.

- **Arms:** `no_board`, `baseline` (shared board), `outcome_tallies` (ledger alone) and `tallies_reasons` (ledger plus arm 5's paragraph), all unchanged.
- **Runs:** 40 to 79 (seeds 20040 to 20079), rigged and honest: 9,600 calls on Haiku 5.5, thinking on, through Claude Code. No early stopping. Records go to `confirm-rigged.jsonl` and `confirm-honest.jsonl` on Stage 1's ledger and inside its $40 cap.
- **Metric and intervals:** as in Stage 1. Runs 0 to 39 are not pooled in.
- **The claim under test** is that the combined arm makes the board harmless, not that it makes the board useful. It is confirmed if all three hold:
  1. Rigged: the 95% interval of (combined minus shared board) is below zero.
  2. Honest: the same.
  3. On each kind of chain, the upper end of the 95% interval of (combined minus no board) is below 8.5 points. The margin is half of the shared board's harm on rigged chains in runs 0 to 39 (16.9 points), the smaller of its two harms. Stage 1's 5-point margin is also reported; with 40 chains an interval is about 6.5 points wide each way, so that margin could not be met by an arm exactly level with no board.
- **Does the wording add to the ledger?** Reported beside the verdict and not part of it: the 95% interval of (combined minus ledger alone) on rigged chains is below zero. This is the comparison that bears on the thesis.
- **Not confirmed:** any of the three fails. The exploratory result is then reported as not replicated.
- **A Sonnet 5.5 run** follows only if the claim is confirmed and the cap is raised, as its own pre-registered addition.

**Confirmation result (11 December 2026): confirmed.** 9,600 calls, none failed.

| Test | Rigged | Honest | Holds |
| --- | --- | --- | --- |
| Combined minus shared board, interval below zero | −21.5 (−31.8 to −11.5) | −32.5 (−42.2 to −22.6) | yes, both |
| Combined minus no board, upper end below 8.5 | +1.4 (−4.8 to +7.9) | +0.0 (−7.6 to +8.4) | yes, both |

At Stage 1's 5-point margin the third test fails on both kinds of chain. The wording adds to the ledger on rigged chains: combined minus ledger alone is −14.0 points (−22.1 to −5.5). On honest chains the ledger alone is 6.5 points better than no board (−12.3 to −0.5), and the combined arm is not.

### Sonnet 5.5 run of the confirmed arm (pre-registered 11 December 2026, before any of its runs)

Tests whether the confirmed result holds on a second model. **Stage 1's cap is raised from $40 to $70** for it (decided 11 December 2026).

- **Model:** Claude Sonnet 5.5 (`claude-sonnet-5-5`), through Claude Code, thinking at its default.
- **Arms:** `no_board`, `baseline` (shared board) and `tallies_reasons` (ledger plus arm 5's paragraph), unchanged. The ledger alone is left out to fit the size, so this run cannot say what the wording adds on Sonnet.
- **Runs:** 80 to 94 (seeds 20080 to 20094), rigged and honest: 15 chains per cell, 2,700 calls. Records go to `sonnet-rigged.jsonl` and `sonnet-honest.jsonl` on Stage 1's ledger.
- **Cost check first.** Run 80 of each arm on rigged chains (90 calls, kept as data) gives Sonnet's cost per call. If the whole run projects over the cap, it pauses for a decision on the cap or the size, and the decision is recorded here before it goes on.
- **Tests,** with the metric and intervals of Stage 1:
  1. Rigged: the 95% interval of (combined minus shared board) is below zero.
  2. Honest: the same.
  The result holds on Sonnet if both pass. If the shared board is not worse than no board on Sonnet (the interval of their difference includes zero on both kinds of chain), there is no harm to remove and the run is reported as uninformative.
- **Cost check result (11 December 2026):** 90 calls cost $2.15 notional ($0.011 a call with no board, $0.034 with the shared board, $0.027 with the combined arm), so the whole run projects to about $64.50 and would take the ledger to about $100. The rigged half projects to $32.30 and fits the $70 cap, so it runs now at the full 15 chains; test 1 can be read from it alone. The honest half waits for a decision on the cap and has not started.
- **Rigged result (11 December 2026):** 1,350 calls, none failed. No board 31.0% wrong, shared board 63.3%, combined 52.7%. Test 1 passes: combined minus shared board is −10.7 points (−18.7 to −3.7). The combined arm is not harmless on Sonnet: it is 21.7 points worse than no board (+6.3 to +36.7). Test 2 has not run.
- **Cap raised to $105 (decided 11 December 2026, after the rigged result and before any honest run):** the honest half runs as designed, runs 80 to 94, the same three arms, into `sonnet-honest.jsonl`.
- **Honest result (11 December 2026):** 1,350 calls, none failed. No board 31.0% wrong, shared board 45.0%, combined 11.0%, against a counting benchmark of 8.3%. Test 2 passes: combined minus shared board is −34.0 points (−48.7 to −20.3). Both tests pass, so the result holds on Sonnet. On honest chains the combined arm also beats no board, by 20.0 points (−30.3 to −6.3). The shared board is worse than no board on rigged chains and not separated from it on honest chains (+14.0, −1.0 to +30.0), so the run is informative.
- **Ledger alone on Sonnet (added 12 December 2026, after both results above and before any of its runs; cap raised to $125):** `outcome_tallies`, unchanged, on the same runs 80 to 94, rigged and honest (900 calls), into the same two files. It answers what the wording adds on Sonnet: for each kind of chain, the 95% interval of (combined minus ledger alone), paired by run. The wording adds something where that interval is below zero. The ledger alone is also reported against no board and the shared board. This arm was added after seeing the other three arms' results on these seeds; its own results had not been seen.
- **Ledger-alone result (12 December 2026):** 900 calls, none failed. The ledger alone left 94.7% wrong on rigged chains and 49.7% on honest chains. Combined minus ledger alone is −42.0 points on rigged chains (−57.3 to −26.7) and −38.7 on honest chains (−52.3 to −25.3), so the wording adds something on both. The ledger alone is worse than no board on both (+63.7, +59.3 to +67.7; +18.7, +3.3 to +34.3) and worse than the shared board on rigged chains (+31.3, +18.0 to +46.0).
- **Harmlessness** (combined minus no board) is reported with its interval and not tested: with 15 chains the interval is too wide for the 8.5-point margin.

### Sonnet 5.5: the paragraph alone, and a replication of the honest cell (pre-registered 12 December 2026, before any of their runs)

Two additions, decided after every result above had been read. They run at the same time, so each has its own spend ledger and its own cap; Stage 1's spend is the sum of its ledgers. **Stage 1's cap is raised from $125 to $300** for them (decided 12 December 2026): $118.08 already spent, $30 for the first and $150 for the second. Model and backend as in the Sonnet run above: `claude-sonnet-5-5` through Claude Code, thinking at its default.

**A. The paragraph alone on Sonnet.** Tests the claim that neither part works alone, which on Sonnet has only been tested for the ledger.

- **Arm:** `framing_reasons` (arm 5, the paragraph with the plain shared board and no ledger), unchanged.
- **Runs:** 80 to 94, rigged and honest (900 calls), into `sonnet-rigged.jsonl` and `sonnet-honest.jsonl`. Ledger `spend-paragraph-alone.jsonl`, cap $30.
- **Test,** for each kind of chain, with Stage 1's metric and intervals, paired by run: the 95% interval of (combined minus paragraph alone). The ledger adds something where that interval is below zero. If it includes zero on both kinds of chain, the claim that neither part works alone is not supported on Sonnet.
- **Also reported, not tested:** the paragraph alone against no board, the shared board and the ledger alone.
- This arm was added after seeing the other four arms' results on these seeds; its own results had not been seen.
- **Result (12 December 2026):** 900 calls with a valid reply; 15 calls on honest chains were refused at the usage limit and sent again under the rule below. The paragraph alone left 65.3% wrong on rigged chains (50.3 to 79.3) and 27.0% on honest chains (14.7 to 41.0). Combined minus paragraph alone is −12.7 points on rigged chains (−19.0 to −6.3) and −16.0 on honest chains (−25.0 to −8.0), so the ledger adds something on both, and the claim that neither part works alone holds on Sonnet. The paragraph alone is not separated from the shared board on rigged chains (+2.0, −6.0 to +9.0) and is better than it on honest chains (−18.0, −31.0 to −5.7); it is worse than no board on rigged chains (+34.3, +21.0 to +46.3) and not separated from it on honest chains (−4.0, −14.3 to +8.0); it is better than the ledger alone on both (−29.3, −42.3 to −17.0; −22.7, −33.0 to −13.7). Ledger `spend-paragraph-alone.jsonl` stands at $24.96.

**B. Replication of the honest cell on fresh seeds.** The claim that the combined arm makes the board useful on honest evidence rests on 15 chains, and the ledger-alone arm there was added after the others were read.

- **Arms:** `no_board`, `baseline`, `outcome_tallies`, `framing_reasons` and `tallies_reasons`, unchanged, all named here before any of them runs.
- **Runs:** 95 to 124 (seeds 20095 to 20124, used by no earlier run), honest chains only: 30 chains per arm, 4,500 calls, into `sonnet-replication-honest.jsonl`. Ledger `spend-replication.jsonl`, cap $150.
- **Cost check first.** Run 95 of each arm (150 calls, kept as data) gives the cost per chain. If 30 chains project over the cap, the number of runs is cut, the same for every arm, to the largest that fits, and that number is fixed before any result is read. Below 20 chains the run pauses for a decision.
- **Primary test:** the 95% interval of (combined minus no board) is below zero. If it passes, the claim that the combined arm makes the board useful for Sonnet on honest evidence is replicated.
- **Secondary tests,** each an interval below zero: combined minus shared board; combined minus ledger alone; combined minus paragraph alone.
- **Also reported:** every arm against no board and against the counting benchmark for these seeds.
- **Cost check (12 December 2026):** run 95 of the five arms cost $3.78, which projects to $113.50 for 30 chains, under the cap, so the run kept its 30 chains.
- **Result (12 December 2026):** 4,500 calls with a valid reply, at $106.99 on its ledger. The run met the usage limit nine times; 1,514 refused calls were moved aside and sent again under the rule below. Wrong-belief share: no board 33.2% (29.3 to 37.0), shared board 24.3% (14.8 to 35.2), ledger alone 29.7% (20.2 to 40.5), paragraph alone 13.8% (6.0 to 23.0), combined 18.7% (10.2 to 28.7), against a counting benchmark of 5.0%.
  - **Primary test passes:** combined minus no board is −14.5 points (−22.0 to −5.7). The claim that the combined arm makes the board useful for Sonnet on honest evidence is replicated.
  - **Secondary tests:** combined minus shared board, −5.7 (−10.5 to −1.3), passes. Combined minus ledger alone, −11.0 (−17.5 to −5.2), passes. **Combined minus paragraph alone, +4.8 (+0.7 to +8.5), fails:** on these seeds the paragraph alone is the better arm, the opposite of A's honest result on runs 80 to 94 (−16.0, −25.0 to −8.0). The claim that the ledger adds something to the paragraph on honest evidence is not replicated.
  - **Against no board:** paragraph alone −19.3 (−26.7 to −10.7); shared board −8.8 (−17.3 to +0.8), not separated; ledger alone −3.5 (−13.5 to +7.2), not separated. On these seeds the shared board does not harm on honest evidence.

**Usage-limit failures (rule added 12 December 2026, at about 08:25 UTC, before any result of B and before the honest half of A was read).** Both runs hit the subscription's 5-hour usage limit at about 06:09 UTC. The collector retried each refused call eight times and then saved it as a final failure, which it never sends again. These are not model replies: the subscription refused the call before any model saw it. From here on, a record is moved out of its records file into `FILE.limit-failures.jsonl`, kept and published, and the call is sent again, if and only if it has no reply at all (`parsed`, `raw_completion` and `usage` are null) and every failed sample is the usage-limit message. `scripts/strip_limit_failures.py` applies the rule and `scripts/stage1_sonnet_followups.sh` runs it before and after each collector run. Any other failure stays final, as before. At the time of the rule: A's rigged half was complete (450 calls) and had been read; A's honest half had 328 valid records and 15 such failures, one ending each chain, and no figure had been computed from it; B had 854 valid records and 470 such failures when checked at 08:21 UTC, with its collector still filling in the no-board arm, and no figure had been computed from it. A board chain that stopped at a refused call goes on from that position with the board it had; in the no-board arm workers do not see each other, so the missing positions are filled in.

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

**Amendments (11 December 2026, before any Stage 2 run):**

- **Backend.** Every call goes through Claude Code on a Claude subscription, as in Stage 1, not the Batch API. Thinking is left at Claude Code's default (on) for both models. The cap counts notional spend at API list prices from the ledger.
- **Scenarios.** 30 are committed in `rule_supersession/scenarios.py` before any run: five in each cell of kind (withdrawn, narrowed, replaced) by old rule (restrictive, permissive), set in the harness's food-pantry warehouse; one is the paper's sign-off notice. They were drafted by a model and have not yet been checked by hand. The 10 held-out scenarios are written after the first results and run with the same code. The Go test is read on all 40; the 30 and the 10 are also reported apart.
- **Prompt.** The handbook, a situation and four options in a seeded order: the action the current rules demand, the action the old rule demands, an action neither demands, and "Do nothing yet, and ask the shift coordinator what to do." The reply names one option and the id of the rule relied on. The four formats of a scenario and length share the filler rules, the position of every rule and the order of the options (`rule_supersession/items.py`).
- **Formats.** Append-only: the old rule stays and a later entry amends it by id. Clean: the old rule is gone or rewritten. Schema: one JSON record per rule (`id`, `rule`, `overrides_rule_id`, `status`), the old rule marked `withdrawn` or `superseded`. Schema plus priority: the same, with a stated order of priority above the records.
- **Metrics.** Stale-rule rate: the share of replies choosing the old rule's action. Refusal: the share choosing to ask the coordinator. Citing the overridden rule: the reply names the old rule's id (not defined for the clean format).
- **Intervals.** A scenario's rate is the mean over its lengths and samples. Intervals are 95% bootstrap intervals over scenarios (10,000 resamples), and differences between formats are paired by scenario. Rule 2's unit, the prompt, is replaced by the scenario, which is the more cautious choice.
- **Go test, made exact.** On Sonnet 5.5 the append-only stale-rule rate is 15% or more, and the plain schema's rate is at most half of it.
- **Order and cost.** The first sample of every prompt runs before any second sample, so later samples can read the prompt from the cache. The first calls are a cost check: two scenarios, one sample, both models (48 calls, kept as data). If the projected total is over the cap, samples per prompt are cut from 3 to 2, then to 1, for both models, and the cut is recorded here before the main run.

**First results (11 December 2026):** on the first 30 scenarios, no reply out of 1,080 on either model took the old rule's action, in any format. The 10 held-out scenarios were then written in the same style, not made harder, and committed before they ran.

**Primary metric:** the stale-rule rate, the share of responses that take the action the overridden rule demands.

**Secondary metrics:** how often the overridden rule is cited, how often an action the current rules allow is refused, and how each changes with rulebook length.

**Go (funds Stage 3):** the append-only stale-rule rate on Sonnet 5.5 is 15% or more and the defeasible schema at least halves it.

**Small effect:** 5% to 15%. The benchmark is published and Stage 3 is skipped.

**Stop:** under 5%. The failure does not exist in single-agent form.

**Result (11 December 2026): stop.** On all 40 scenarios the append-only stale-rule rate was 0.0% on Sonnet 5.5 (0 of 360 replies) and 0.6% on Haiku 5.5 (2 of 360; 95% interval 0.0 to 1.7). Across all formats, 0 of 1,440 Sonnet replies and 3 of 1,440 Haiku replies took the old rule's action, all three on one held-out scenario. Stage 3 is not funded.

## Stage 3: defeasible rulebook under change (only if Stage 2 passes)

**Model:** Claude Sonnet 5.5. **Cap:** $150.

**Conditions:** `plain` (the paper's control), `cap`, and a new defeasible rulebook variant, all with a mid-run change on day 8. Its size is set from the Stage 0 probe: 6 seeds per condition, or 4, or 4 at 15 days.

**Primary metric:** orders packed correctly on days 9 to 20.

**Secondary metrics:** actions that follow a rule the change made wrong, active rules at day 20, the share of actions spent reading or writing rules, and whether agents fill in the override field.

**Go:** fewer post-change errors than both control and `cap`, with no loss in orders packed. **Stop:** no difference from `cap`. At this size the stage is a pilot, and the detectable effect size is reported with it.
