# Held-out Qwen3 8B, repetition 1 (seed 4016, 2026-11-08)

Same design, frozen sources and 8192-context trial profile as [repetition 0](../heldout_8b_20261108/README.md); fresh directory and cache, decoding seed 4016. 105 generation rows (g1) and 150 recovery rows (g2x).

Result: identical to repetition 0 on all 255 rows (G1-B-dag 8/15, G1-A-dag 5/15, G1-A 2/15, all other systems and every recovery system including full TF 0/15; no fault realized). At temperature 0 the 8B model is deterministic here, so the seed change gives no independent sample. 7 (g1) and 8 (g2x) experiment-invalid rows retained. Audit 0 errors; exact offline replay unchanged, 0 new inference tokens.
