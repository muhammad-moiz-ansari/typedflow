# Handoff to Raahim (2026-11-08, from Basit)

Everything is on `main` and `dev-basit`. Experiments are finished. Latest results: [results/final_stats_20261108/README.md](../results/final_stats_20261108/README.md) (flat CSVs for every held-out run).

## Done since the last handoff
- Held-out Qwen3.5 4B: reps 0-2 on the 15-task subset, LangGraph baseline reps 0-2, and the other 45 test tasks (rep 0).
- Held-out Qwen3 8B (8192 trial profile): reps 0-2 on the 15-task subset, all grids, and the other 45 tasks (rep 0).
- Paper source `submission/paper/main.tex` updated (three-repeat table, 8B text, new 60-task table `tab:full60`); README, PENDING, PROGRESS, status doc and the source ZIP updated. All audits 0 errors, exact offline replay.

- **X1 (exploratory recovery on plans that already work):** `results/x1_exec_recovery_4b_20261108` (700 rows), `results/x1_exec_recovery_8b_20261108` (945 rows), summaries in `results/x1_summary_20261108` (`tools/analyze_x1.py`). It is the only data that actually compares recovery policies: E0 recovers none of the faulted runs, E1 fixed retry/fallback recovers 10-16 per model and rate, E3/TF add 3-4 cells for 4B and none for 8B. The paper has a new subsection and table `tab:x1`.

## Assigned to Raahim (in this order; all experiments are finished, nothing needs the GPU)
Owner of every item below: **Raahim**. Basit has no LaTeX on his laptop and is not doing these.
1. **Check every number in `submission/paper/main.tex`** against `results/final_stats_20261108/summary_by_condition.csv` and `results/x1_summary_20261108/*.csv`. Focus: abstract, the held-out section, tables `tab:heldout`, `tab:full60` and `tab:x1`, limitations and conclusion. Also read the abstract, introduction and limitations for leftover older wording ("not run", "fifteen tasks only", "two repetitions"). Fix mismatches in `main.tex` and rebuild the source ZIP.
2. **Build the PDF.** Upload `output/source/Phase2_G2-03_23I-0612_Source_DRAFT.zip` to Overleaf (IEEEtran) or run `tectonic main.tex` / `latexmk -pdf main.tex` in `submission/paper`. It must be **8-10 pages including references**. The new text adds two tables and about 40 lines, so expect to trim: first shorten the 8B repetition detail and the ablation paragraph, then shrink table fonts. Look at every page (tables render, no overflow). Delete `output/pdf/PDF_NEEDS_REBUILD.md`, save the PDF in `output/pdf/`.
3. **Run Turnitin similarity and the AI-writing report on the exact final PDF** (not an older build) and keep both reports for the group head.
4. **Create the `phase2-final` tag** after the PDF is final, and give the group head the repo and release links.
5. **Group head submits by 11:55 PM PKT Sunday 8 Nov 2026:** PDF, source ZIP, both Turnitin reports, repo/release links.
6. *Optional, only if time remains after 1-5:* (a) LangGraph R-L on the other 45 tasks (adapt `results/heldout_rl_reps_20261108/driver.py` with the task list from `results/heldout_rest45_4b_20261108/driver_shared.py`; needs the frozen checkout at `v1-freeze`, a clean tree and `tools/gpu_guard.py`); (b) more X1 fault repetitions (change `FAULT_REPS` in `results/x1_exec_recovery_4b_20261108/driver_shared.py`); (c) G1-A-dag plans as a second X1 plan source. Do not change prompts, validators or budgets.

## Caveats to keep in the paper
- The headline is negative: full TF solves 4/60 (4B) and 0/60 (8B); the validated DAG is the clear gain (20/60 and 27/60). Realized faults are rare, so the recovery comparison cannot separate E1/E3/TF.
- 8B repetitions 1-2 of the generation and recovery grids equal repetition 0 exactly (temperature 0). The 45 added tasks have one repetition.
- The 8B used the separate 8192-context trial profile; the canonical 4096 config is unchanged.
- Do not change prompts, validators or budgets and re-run: the held-out result is frozen at `v1-freeze` (`839b8ca`).
- Deadline: group head submits by 11:55 PM PKT Sunday 8 Nov.
