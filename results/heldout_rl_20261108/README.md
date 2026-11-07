# Held-out LangGraph (R-L) baseline — 8 November 2026

**30 observations: 15 predeclared held-out test tasks x fault rates 0 and .25 x repetition 0 (seed 4015), canonical Qwen3.5 4B, local Ollama, no paid API.**
This is the R-L part of the approved reduced plan that was left out of the 420-row evaluation. It ran on the unchanged `v1-freeze` commit (`839b8ca`) with the same task IDs, profile and approved plan hash (`frozen-identity.json`); nothing was tuned on test results. One repetition: descriptive only, no significance claim.

| Rate | Oracle pass | By domain (crm / product / scheduling) | Experiment-invalid rows | Faults realised |
| --- | ---: | --- | ---: | ---: |
| 0 | 4/15 | 4/5, 0/5, 0/5 | 1 | 0 |
| .25 | 2/15 | 1/5, 1/5, 0/5 | 2 | 7 (1 more target rejected) |

At .25, 1 of the 7 realised-fault runs passed the oracle. Policy calls: 37 (rate 0) and 33 (.25); tool calls 29 and 25; 45 fresh model calls in total, zero API charges.

Retained failures (kept, not replaced): `scheduling_book_earliest_02` hit Ollama HTTP 500 "token repeat limit reached" at both rates; `product_budget_shortlist_02` failed the policy format at rate 0 and hit the run-wide safety limit at .25. Their token usage is unknown, so `usage_complete` is false for those groups (unknown is not recorded as zero).

## How to read it next to the other held-out results (same 15 tasks, rep 0)

Manual M0 passes 15/15 fault-free and 3/15 at .25; manual M1 passes 15/15 and 5/15; full TypedFlow passes 0/15 at both rates; the best TypedFlow generation arm (G1-B-dag, no faults) passes 6/15. R-L is a reactive model-driven agent: 4/15 and 2/15. These are descriptive single-run counts on 15 tasks. They do not show that TypedFlow beats or loses to R-L.

## Verification

`replay-comparison.json` and `replay_rl.py`: replaying from the recorded SQLite cache gives 30 identical observations with zero fresh inference (provider errors replay as recorded errors). Logs: `run.log`, `launcher.log`. Peak GPU 72 C under `tools/gpu_guard.py`.

## Provenance note

Same commit and Sherpa pin as the 420-row run. The experiment-source hashes differ from `results/heldout_reduced_20261107/frozen-identity.json` because this frozen checkout was made on a different machine (line endings / install path); both values are recorded in `frozen-identity.json`. The frozen product test file was restored byte-for-byte from `results/heldout420_20261107/raw-snapshots.zip`.
