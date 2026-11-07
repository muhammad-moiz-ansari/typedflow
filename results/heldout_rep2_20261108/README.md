# Held-out repetition 2 — 8 November 2026

**360 model observations (seed 4017) plus 60 manual controls: the same 15 predeclared test tasks, systems, rates, prompts, models and budgets as repetitions 0 and 1.** Canonical Qwen3.5 4B, local Ollama, no paid API, unchanged `v1-freeze` sources (`839b8ca`), run under `tools/gpu_guard.py`. Fresh directory; other repetitions are never pooled into these rows. `base/runs.jsonl` also holds regenerated deterministic manual rows for repetitions 0 and 1; use `rep == 2` only. Nothing was tuned on test results. Approval: group head's 450-first amendment ("if i get time we can do that") and the operator's instruction to run the remaining repetitions (2026-11-08).

## Results (oracle pass out of 15 tasks)

| Grid / system | Rep 0 | Rep 1 | Rep 2 |
| --- | ---: | ---: | ---: |
| g1 B0 / G1-A / G1-A-dag / G1-B-dag | 0 / 2 / 4 / 6 | 0 / 2 / 4 / 5 | 0 / 2 / 4 / 5 |
| g1 E0 / G1-U2 / G1-V2 | 0 / 0 / 1 | 1 / 0 / 1 | 1 / 0 / 1 |
| g2 full TF, rate 0 / .25 | 0 / 0 | 1 / 1 | 1 / 1 |
| g2 E0 rate 0 / .25 | 0 / 0 | 1 / 0 | 1 / 1 |
| g2 E1, E3 (each rate) | 0 | 1 | 1 |
| ablation no-validator / no-history (.25) | 1 / 0 | 2 / 1 | 2 / 1 |
| g3 budget caps 0,1,2,4,10 (each cap) | 0 | 1 | 1 |
| manual M0 rate 0 / .25 | 15 / 3 | 15 / 3 | 15 / 2 |
| manual M1 rate 0 / .25 | 15 / 5 | 15 / 8 | 15 / 10 |

Experiment-invalid observations are 40 of the 360 generated rows in every repetition (g1 9, g2 16, ablation 5, g3 10) and stay retained; formal confirmatory reporting is still blocked. Audit: 0 contract errors in all four grids.

## What repetition 2 shows

- Generation is stable across seeds 4016 and 4017 for the DAG arms and G1-V2; the full TF passes only `scheduling_local_time_02` (rate 0 and .25), again the only task. In repetition 2 that pass at rate .25 had **no fault injected**, so it is not a recovery example.
- Recovery evidence this repetition: only one observation realised a scheduled fault and recovered, the no-validator ablation on `product_currency_quote_02` (malformed output on `check_stock`, one deterministic retry, passed). Two other no-validator observations took `invalid_proposal` then `abstain` decisions. No model-proposed patch was ever accepted and succeeded.
- Manual controls vary only through the repetition-specific fault schedule: M1 passes 5, 8 and 10 of 15 at .25 across the three repetitions; M0 passes 3, 3 and 2.

## Verification

`verified-replay/{g1,g2,abl,g3}`: replaying every row from the recorded cache with `replay_heldout_records.py` gives 105, 150, 30 and 75 identical observations and **0 new inference tokens**. Logs: `*.log`, `launcher.log`. The SQLite cache is a backup copy of the repetition-1 cache (which includes repetition 0) plus repetition-2 responses.
