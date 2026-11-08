# Held-out Qwen3.5 4B on the other 45 test tasks, repetition 0 (2026-11-08)

The 45 executable test tasks that are not in the predeclared 15-task subset (so, with the 15-task subset, all 60), run on the unchanged `v1-freeze` sources: same prompts, validators, budgets, fault schedule, seed 4015. Fresh directory and cache. No tuning of any kind after seeing results.

| Grid | Rows | Result (correct / 45) |
|---|---|---|
| g1 generation | 315 | B0 0, G1-A 7, G1-A-dag 8, G1-B-dag 14, E0 4, G1-U2 1, G1-V2 3 |
| g2 recovery, rate 0 / .25 | 450 | B0 0 / 0; E0 4 / 3; E1 4 / 4; E3 4 / 4; full TF 4 / 4 |
| abl, rate .25 | 90 | no-history 4, no-validator 5 |
| g3 caps (0,1,2,4,10), rate .25 | 225 | full TF 20 (4 per cap) |
| base, manual M0 / M1, rate 0 | 180 | 39 / 39 (13 per domain of 15) |
| base, manual M0 / M1, rate .25 | | 14 / 20 |

Realized faults are still rare: 1 per recovery system at rate .25, 4 in the no-validator ablation (28 recovery decisions), 5 across the caps. Experiment-invalid rows retained: g1 22, g2 48, abl 15, g3 30. Audit: 0 contract errors in all four grids. Exact offline replay (`verified-replay/`, `replay_rest.py`): all 1,080 rows unchanged, 0 new inference tokens. Replay loads the tasks from the committed task files because the builder emits the inputs in a different key order, which changes the prompt hash.

Manual controls make no model call, so the profile is only a label. Manual plans fail 2 of 15 tasks per domain even without faults, which marks tasks the authored plans do not solve.
