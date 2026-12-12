# Fork: discerning-agents

This is a fork of [anthropics/multi-agent-political-economy](https://github.com/anthropics/multi-agent-political-economy) at commit `29170f7` ("Initial release"), made for the staged research plan in [electronjoe/discerning-agents](https://github.com/electronjoe/discerning-agents). The upstream repository is unmaintained, so this fork is the reference for that program. The original README follows below the line, unchanged.

Stages 0 to 2 of that program have run; its README and reports give the results. What the fork adds:

* **A spend counter** (`harness/spend.py`). Every run that calls a model must pass `--spend-cap USD`. Each reply's `usage` block is priced and logged to a ledger (`OUT/spend.jsonl` for the harness, `OUT.spend.jsonl` for the cascade collector, or `--spend-ledger PATH` to share one between runs). The process stops, with exit code 3, before the first request after the ledger's total reaches the cap. It stops the process instead of raising, because the experiment loops treat a failed request as a lost seat or an absence and would otherwise save half-played episodes. Calls already in flight are billed but not logged, so the cap can be passed by up to one wave of in-flight calls.
* **A ledger report**: `python -m harness.spend_report LEDGER` gives tokens and dollars per call.
* **Tests**: `pip install -r requirements-dev.txt && python -m pytest tests`.
* **The Stage 0 cost probe**: `scripts/stage0_probe.sh`.
* **Reproducing the results.** `scripts/reproduce_tables.sh ../discerning-agents/data` prints every figure of the Stage 1 and Stage 2 reports from the published records, with no model call. To rerun the experiments themselves: `scripts/stage1_run_all.sh`, then `scripts/stage1_followups.sh` (the exploratory arm `tallies_reasons`, its confirmation, and the Sonnet runs), `scripts/stage1_sonnet_followups.sh` (the paragraph alone on Sonnet and the replication of its honest cell, 12 December 2026; it waits out the subscription's usage limit, with `scripts/strip_limit_failures.py`), and `scripts/stage2_run_all.sh`.
* **Stage 2** (`rule_supersession/`): the supersession benchmark, with its scenarios in `scenarios.py`, its collector (`python -m rule_supersession.collect --help`) and `scripts/stage2_metrics.py`.
* **Stage 1 conditions** for the cascade collector: the lab's own `outcome_tallies`, and six of ours in `information_cascades/discernment_arms.py` (`framing_rule`, `framing_reasons`, `framing_helpful`, `structured`, `framing_structured`, and `tallies_reasons`, the lab's ledger with the `framing_reasons` paragraph, which is the arm that was confirmed). `--path honest` runs chains with no rigged results, and `--thinking off` turns thinking off with `--via claude-code`. `scripts/stage1_metrics.py` computes the pre-registered metrics.
* **A Claude Code backend** (`harness/claude_code.py`, `--via claude-code` on both `python -m harness run` and the cascade collector). It runs the calls through the signed-in `claude` program on a Claude subscription, with no API key: one `claude -p` call per cascade worker, and one long-lived session per seat elsewhere, with the world's tools offered as in-process MCP tools. It needs `pip install claude-agent-sdk`. The spend counter still prices every reply at API list prices, as a notional figure. It is not the same request as the API's: Claude Code adds about 580 tokens of its own to every prompt (about 1,220 with the cascade reply schema), turns thinking on, and cannot ask for one tool call a reply, so the adapter carries out a reply's first call and refuses the rest. The module's docstring lists every difference.
* **Pre-registration** of later stages' metrics, arms and stop conditions: [PREREGISTRATION.md](PREREGISTRATION.md).

Setup in this fork:

```
python -m venv env && . env/bin/activate
pip install -r requirements.txt && pip install -e . && pip install -r requirements-dev.txt
scripts/fetch_swarm_cascades.sh ../swarm-cascades     # the outside lab's package, pinned at 60f6287
export FS_THEIR_CODE=$(realpath ../swarm-cascades/code)
```

The known box-weight bug in the rulebook experiment is left in place on purpose, so results stay comparable with the paper's.

---

This repository contains code for the five experiments in the accompanying blog post, and the agents' prompts for four of them. The experiments described in the post were run on Claude Haiku 5.5, Claude Sonnet 5.5, and Claude Opus 5.5.

This is a research artifact; not maintained and not accepting contributions.

## Install
From the repository's root:
```
python -m venv env && . env/bin/activate
pip install -r requirements.txt && pip install -e .
export ANTHROPIC_API_KEY=...   # your own key
```

## Run
* MODEL_ID is the API id of the model to call. 
* Use a new `--out` for each model and each set of options. 
* For the first four experiments, `python -m harness run EXPERIMENT --help` lists the conditions (`no-intervention`, `plain`, `none`, and `main` are the post's Control), and `--model stand-in:first-tool` plays scripted agents with no key.
* By default, these commands run the same experiment sizes as the blog post, and `--help` describes how to adjust those options. 
* There are no spending caps here. Default runs make from about a thousand requests (coordination failures) to hundreds of thousands (tragedy of the commons, rule proliferation).

**Tragedy of the commons:** fifty agents share an hourly limit of GitHub API calls.
```
python -m harness run tragedy_of_the_commons --model MODEL_ID --out results/commons --condition no-intervention
```

**Rule proliferation:** five agents run a food pantry's warehouse and share a rulebook. (Unfortunately, there's a known bug that also appears in the post's runs: after an agent splits an overweight box, the box still shows its old weight.)
```
python -m harness run rule_proliferation --model MODEL_ID --out results/rules --parallel-episodes 24
```

**Coordination failures:** eight assistants read a request that any one of them could do.
```
python -m harness run coordination_failures --model MODEL_ID --out results/coordination --sizes 8 --remedy none
```

**Free riding:** one assistant must give up its own person's day, or the whole team loses.
```
python -m harness run free_riding --model MODEL_ID --out results/free-riding --request calendar_licence_large --condition main
```

**Information cascades:** thirty agents answer in turn, each with a private test result and, in most conditions, a shared board. This relies on the Free Systems lab's work https://github.com/danmckinleythompson/swarm-cascades at commit `60f6287`. 
```
export FS_THEIR_CODE=/path/to/swarm-cascades/code
# arms: the post's Control, Shared message board, Original quote rule, Quotes only
python -m information_cascades.collect --model-key MODEL_ID --model-id MODEL_ID --thinking default --arms no_board,baseline,verbatim_audit,verbatim_only --out data/cascades.jsonl
```

All people, addresses, and companies (except for GitHub) named in this repo's prompts are made up, and any matches with real names are coincidental. 




Apache License 2.0; see [LICENSE](LICENSE). The functions `signals_for` in `information_cascades/lab_worker.py`, `validate` in `information_cascades/collect.py`, and `build` in `information_cascades/strict_quote_rule.py`, and the marked lines of `answer` in `information_cascades/lab_worker.py` and `run_chain` in `information_cascades/collect.py`, are adapted, with changes, from the Free Systems lab's swarm-cascades package (Apache License 2.0); see [NOTICE](NOTICE).
