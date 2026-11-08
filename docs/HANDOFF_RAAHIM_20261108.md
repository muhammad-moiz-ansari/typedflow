# Handoff to Raahim (2026-11-08, from Basit)

Everything is on `main` and `dev-basit`. Experiments are finished. Latest results: [results/final_stats_20261108/README.md](../results/final_stats_20261108/README.md) (flat CSVs for every held-out run).

## Done since the last handoff
- Held-out Qwen3.5 4B: reps 0-2 on the 15-task subset, LangGraph baseline reps 0-2, and the other 45 test tasks (rep 0).
- Held-out Qwen3 8B (8192 trial profile): reps 0-2 on the 15-task subset, all grids, and the other 45 tasks (rep 0).
- Paper source `submission/paper/main.tex` updated (three-repeat table, 8B text, new 60-task table `tab:full60`); README, PENDING, PROGRESS, status doc and the source ZIP updated. All audits 0 errors, exact offline replay.

## Assigned to Raahim (in this order)
1. **Review the paper numbers.** Check every figure in `main.tex` against `results/final_stats_20261108/summary_by_condition.csv` (abstract, held-out section, both tables, limitations). Fix any mismatch.
2. **Rebuild the PDF** (no LaTeX on Basit's laptop): upload `output/source/Phase2_G2-03_23I-0612_Source_DRAFT.zip` to Overleaf (IEEEtran) or run `tectonic`/`latexmk`. It must be 8-10 pages including references; the new text adds two tables and about 40 lines, so trim if over. Inspect every page. Delete `output/pdf/PDF_NEEDS_REBUILD.md` when done.
3. **Turnitin similarity + AI-writing reports** on the exact final PDF (group head submits these).
4. **Tag `phase2-final`** after the PDF is final, and give the group head the repo/release links.
5. Optional, only if time remains: LangGraph R-L on the other 45 tasks (driver pattern in `tmp/run_heldout_rl_rest.py` is not committed; adapt `results/heldout_rl_reps_20261108/driver.py` with the task list from `results/heldout_rest45_4b_20261108/driver_shared.py`; needs the frozen checkout at `v1-freeze`, a clean tree and the GPU guard).

## Caveats to keep in the paper
- The headline is negative: full TF solves 4/60 (4B) and 0/60 (8B); the validated DAG is the clear gain (20/60 and 27/60). Realized faults are rare, so the recovery comparison cannot separate E1/E3/TF.
- 8B repetitions 1-2 of the generation and recovery grids equal repetition 0 exactly (temperature 0). The 45 added tasks have one repetition.
- The 8B used the separate 8192-context trial profile; the canonical 4096 config is unchanged.
- Do not change prompts, validators or budgets and re-run: the held-out result is frozen at `v1-freeze` (`839b8ca`).
- Deadline: group head submits by 11:55 PM PKT Sunday 8 Nov.
