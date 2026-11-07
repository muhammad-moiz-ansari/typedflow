# Held-out repetition 1 — 8 November 2026

**360 model observations (seed 4016) plus 60 manual controls: same 15 predeclared test tasks, systems, rates, prompts, models and budgets as the 420-row repetition 0.** Canonical Qwen3.5 4B, local Ollama, no paid API, unchanged `v1-freeze` sources (`839b8ca`), run under `tools/gpu_guard.py` (peak GPU 82 C, stop limit 83 C). Fresh directory; repetition 0 is never pooled into these rows. `base/runs.jsonl` also contains regenerated deterministic repetition-0 manual rows; use `rep == 1` only. Nothing was tuned on test results. Approval: group head's 450-first amendment and the operator's "A then B" (`approval.json`).

## Results (oracle pass out of 15 tasks; invalid rows retained)

| Grid / system | Rep 0 | Rep 1 |
| --- | ---: | ---: |
| g1 B0 / G1-A / G1-A-dag / G1-B-dag | 0 / 2 / 4 / 6 | 0 / 2 / 4 / 5 |
| g1 E0 / G1-U2 / G1-V2 | 0 / 0 / 1 | 1 / 0 / 1 |
| g2 full TF, rate 0 / .25 | 0 / 0 | 1 / 1 |
| g2 E0, E1, E3 (rate 0 and .25 each) | all 0 | 1,0 / 1,1 / 1,1 |
| ablation no-validator / no-history (.25) | 1 / 0 | 2 / 1 |
| g3 budget caps 0,1,2,4,10 (.25), total of 75 | 0 | 5 |
| manual M0 rate 0 / .25 | 15 / 3 | 15 / 3 |
| manual M1 rate 0 / .25 | 15 / 5 | 15 / 8 |

Experiment-invalid rows are the same as repetition 0 (g1 9, g2 16, ablation 5, g3 10) and remain retained; formal confirmatory reporting is still blocked. Audit: 0 contract errors in all four grids.

## What changed from repetition 0

- Outcomes differ on 85/105 (g1), 143/150 (g2), 28/30 (ablation), 70/75 (g3) comparisons, so a different seed does change plans. With only two repetitions and 15 tasks this is variability, not an estimate of it.
- In g2, full TF now passes **1/15 at each rate (`scheduling_local_time_02`, both rates)**. At rate .25 this run realised one injected fault, took one recovery decision and finished correctly. The recovery was one deterministic retry with no model call (malformed-output fault on `convert_timezone`), not a model-proposed patch. It is the first held-out generated plan that passes validation, meets a fault and finishes correctly; the same task also accounts for all five g3 budget-cap passes (1/15 at every cap, so the caps do not separate). It is one task in one repetition: it does not show general repair effectiveness. The other 14 tasks fail before execution (invalid plan or provider error), as in repetition 0.
- Across g2, ablation and g3 only 13 observations realised any fault (repetition 0: none in g2 and two in the ablation), so recovery is still barely exercised.
- Manual M1 passes 8/15 at .25 versus 5/15 in repetition 0; the manual plans are fixed, so the difference comes only from the different fault schedule for repetition 1.

## Verification

`verified-replay/{g1,g2,abl,g3}`: replaying every row from the recorded cache with `replay_heldout_records.py` gives 105, 150, 30 and 75 identical observations and **0 new inference tokens**. Provider errors replay as recorded errors. Run logs are `*.log` and `launcher.log`. The SQLite cache is a backup copy of the repetition-0 cache plus repetition-1 responses.

## Limits

Two repetitions of 15 tasks (the third was not run), Qwen 4B only, no held-out secondary model. Descriptive counts only; the repetition-0 and repetition-1 tables must not be pooled into a confidence claim.
