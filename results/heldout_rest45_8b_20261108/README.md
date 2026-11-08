# Held-out Qwen3 8B on the other 45 test tasks, repetition 0 (2026-11-08)

The 45 executable test tasks outside the predeclared 15-task subset, on the unchanged `v1-freeze` sources, seed 4015, using the separate 8192-context trial profile (`qwen3-8192-trial.json`; canonical 4096 config unchanged). Fresh directory and cache. No tuning.

| Grid | Rows | Result (correct / 45) |
|---|---|---|
| g1 generation | 315 | B0 0, G1-A 7, G1-A-dag 13, G1-B-dag 19, E0 0, G1-U2 0, G1-V2 0 |
| g2x recovery, rate 0 / .25 | 450 | all systems including full TF: 0 / 0; 1 recovery decision each for E1, E3, TF at .25; no realized fault |
| abl, rate .25 | 90 | no-history 0, no-validator 6 (6 realized faults, 28 recovery decisions) |
| g3 caps (0,1,2,4,10), rate .25 | 225 | full TF 0 at every cap; no realized fault |

Experiment-invalid rows retained: g1 38, g2x 50, abl 13, g3 30. Audit: 0 contract errors. Exact offline replay (`verified-replay/`, `replay_rest.py`): all 1,080 rows unchanged, 0 new inference tokens. The manual controls make no model call and are the same as the 4B ones (`../heldout_rest45_4b_20261108/base`).
