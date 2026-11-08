# All held-out statistics in one place (2026-11-08)

Built by `python tools/build_final_stats.py` from the committed evidence only (no model, no inference).

- `all_rows.csv`: one line per observation (5,160 rows), every held-out run, invalid rows included. Columns: folder, stage, model, task_set (`subset15` or `rest45`), system, task_id, rep, fault_rate, oracle_pass, experiment_valid, faults_realised, recovery_decisions. The manual-control folders repeat deterministic rows across repetitions, so deduplicate by (system, task_id, fault_rate) if you count them.
- `summary_by_condition.csv`: attempted / correct / invalid rows / realized faults / recovery decisions per (model, task set, stage, system, fault rate, rep, folder).

## Where each run lives (`results/`)

| Folder | What |
|---|---|
| `heldout420_20261107` | 4B, 15 tasks, rep 0 (420 rows) |
| `heldout_rep1_20261108`, `heldout_rep2_20261108` | 4B, 15 tasks, reps 1 and 2 |
| `heldout_rl_20261108`, `heldout_rl_reps_20261108` | LangGraph R-L, 15 tasks, reps 0-2 |
| `heldout_8b_20261108`, `heldout_8b_rep1_20261108`, `heldout_8b_rep2_20261108` | 8B, 15 tasks, reps 0-2 (all grids) |
| `heldout_8b_base_20261108` | manual controls under the 8B label (reps 0-2) |
| `heldout_rest45_4b_20261108`, `heldout_rest45_8b_20261108` | the other 45 test tasks, rep 0, all grids, each model |

## Headline: 60 test tasks, repetition 0, correct / 60 (4B | 8B)

G1-B-dag 20 | 27; G1-A-dag 12 | 18; G1-A 9 | 9; G1-V2 4 | 0; E0 4 | 0; G1-U2 1 | 0; B0 0 | 0. Full TF 4 | 0 at both fault rates; no-validator ablation 6 | 7; no-history 4 | 0; every budget cap 4 | 0; manual M0 / M1 54 / 54 fault-free, 17 / 25 at rate .25. LangGraph (15 tasks only): 4/15 and 2/15 in every repetition.

## Exploratory X1 (recovery on plans that already work)

Separate from the pre-registered grids: `results/x1_exec_recovery_{4b,8b}_20261108` (700 and 945 rows) and summaries in `results/x1_summary_20261108` (see its README). Not included in `all_rows.csv`.
