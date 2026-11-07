# Held-out LangGraph (R-L) baseline, repetitions 0-2 — 8 November 2026

**90 observations: 15 predeclared test tasks x fault rates 0 and .25 x repetitions 0, 1, 2 (seeds 4015-4017), canonical Qwen3.5 4B, no paid API,** on the unchanged `v1-freeze` sources, guarded, nothing tuned. Repetition 0 here is a **fresh-cache re-run** of the original `results/heldout_rl_20261108` rows (which remain the official repetition-0 evidence); the re-run reproduces all 30 original oracle outcomes.

| Rep | Rate 0 pass | Rate .25 pass | Invalid rows (0 / .25) | Realised-fault obs at .25 | passed among them |
| --- | ---: | ---: | --- | ---: | ---: |
| 0 | 4/15 | 2/15 | 1 / 2 | 7 | 1 |
| 1 | 4/15 | 2/15 | 1 / 2 | 6 | 1 |
| 2 | 4/15 | 2/15 | 1 / 1 | 7 | 1 |

The ReAct agent is nearly seed-invariant at temperature 0: the same 4 fault-free and 2 faulted passes each time. Retained failures (never replaced): `scheduling_book_earliest_02` (Ollama HTTP 500 token-repeat limit) and `product_budget_shortlist_02` (policy-format error at rate 0, run-wide safety limit at .25) in every repetition, plus `product_ram_shortlist_02` at .25 in repetition 1.

Compare with the typed system on the same tasks (see `../heldout_rep2_20261108/README.md`): full TF passes 0, 1 and 1 of 15; manual M0/M1 15/15 fault-free. Descriptive counts on 15 tasks only; they do not show that either approach is superior.

Verification: `replay-comparison.json` / `replay_rl_reps.py` reproduce all 90 observations from the recorded cache with zero fresh inference. Provenance note as in `../heldout_rl_20261108/README.md` (same commit and Sherpa pin; source hashes differ because the frozen checkout was made on this machine).
