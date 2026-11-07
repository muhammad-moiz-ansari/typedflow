# Dev batch started 6 November, completed 7 November 2026

Read [the technical handoff](../../docs/DEV_VALIDATION_20261107.md) first. These are dev observations, not held-out research results. Replays and repeated pilot tasks are not independent samples.

| Path | Meaning |
|---|---|
| `r1-g1`, `r2-g1` | Two 21-row primary-model generation trials; the second prompt paragraph was reverted |
| `r1-replay` | Early 21-row cache replay of the retained hint variant |
| `full-g1-qwen35` | Original 105-row primary live grid, retained with provider failures and the original DAG pool defect |
| `g1-qwen35-verified-replay` | Authoritative corrected primary reconstruction; 14 controls repaired from observed paired first candidates, all other outcomes/versions/usage preserved |
| `full-g1-qwen3-8192` | **21-row viability/warmup**, despite its historical folder name; not a full grid |
| `g1-qwen3-8192-corrected` | Corrected-source 105-row 8B grid; shares the warmup profile/cache |
| `g1-qwen3-8192-verified-replay` | All 105 8B outcomes/versions/logical usage verified offline |
| `g2-qwen35`, `g3-qwen35`, `abl-qwen35`, `g2x-qwen3-8192` | Requested small recovery/ablation pilots: 30/15/6/30 rows |
| `controlled-live`, `controlled-replay` | Five separately labelled manual-plan recovery cases; no scripted model replies; failures remain failures |
| `context-boundary.json` | Actual overflow rejection, with unknown token counts preserved |
| `qwen3-8192-dev.json`, `qwen3-8192-loaded-state.json`, `environment.json` | Trial profile, active server context/VRAM and pinned environment |
| `guard_logs`, `offline-tests.txt` | Runtime/cooling history and 615-test result |
| `batch-summary.json`, `build_summary.py` | Per-condition counts and qualified timing scenarios; run builder from repo root |
| `*.sqlite` | Dedicated live-origin caches; provider failures are replayed from source call ledgers, never stored as successful responses |
| `run_remaining.ps1` | Execution copy of the remaining-run sequence, originally run from `tmp/`; copy there before executing |

Formal g1 tables are deliberately blocked by 15 provider-invalid observations in each model grid. `dev-diagnostics.json` provides transparent descriptive counts, including first recorded candidate validity (which can follow allowed format repair), final validity, execution and oracle success. It must not be treated as a filtered successful benchmark.

`replay-comparison.json` links derived rows to their source observations. The primary reconstruction restores the intended unvalidated DAG control using the first request already observed in the validated DAG arm; it never chooses a regenerated or oracle-passing candidate.

Two superseded intermediate reconstructions remain locally under ignored `tmp/superseded-dev-replays`; the verified directories above are the review artifacts. Historical Phase 1 files are untouched.

For byte-level checksums across operating systems, raw-text-snapshots.zip preserves the original physical text and execution scripts before Git line-ending conversion; see snapshot-manifest.json.
