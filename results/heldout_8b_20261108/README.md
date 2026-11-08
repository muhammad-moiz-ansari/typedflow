# Held-out Qwen3 8B, repetition 0 (2026-11-08)

Secondary-model run of the 15 predeclared held-out test tasks on the unchanged `v1-freeze` sources (seed 4015, temperature 0, 1500-token output cap).

**Profile caveat:** this used the separate 8192-context trial profile (`qwen3-8192-trial.json`, a copy of `results/devbatch_20261106/qwen3-8192-dev.json`), because the canonical 4096-context config is unchanged and was not edited. The driver asserts the model, digest and canonical `num_ctx`.

| Grid | Rows | Result (correct / 15) |
|---|---|---|
| g1 generation | 105 | B0 0, G1-A 2, G1-A-dag 5, G1-B-dag 8, E0 0, G1-U2 0, G1-V2 0 |
| g2x recovery (rates 0, .25) | 150 | B0, E0, E1, E3 and full TF: 0 at both rates; no scheduled fault was realized |

Experiment-invalid rows are retained: 7 in g1, 8 in g2x. Audit: 0 contract errors. Exact offline replay (`verified-replay/`, `replay_heldout_records.py`): all 255 rows unchanged, 0 new inference tokens.

Repetitions 1 and 2 are in sibling folders (identical outcomes). Only the g1 and g2x grids were run for this model; the ablation, budget-cap and manual grids were not run. Formal reporting stays blocked.
