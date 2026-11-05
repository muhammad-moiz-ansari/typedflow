# Phase 6 stubbed dev evidence — 2026-11-05

These are **integration pilots, not live model results or frozen experiments**.
The actual pinned Sherpa runtime, deterministic tool sandbox/fault injector,
Ollama adapter and SQLite cache ran against a manual-fixture Ollama transport.
Its usage counts are synthetic and its repair response explicitly abstains.
Only the first declared dev case from each of CRM, product and scheduling was
used, repetition 0. No held-out model runs, model downloads or paid APIs occurred.

| Experiment | Conditions | Rows | Oracle failures | Invalid rows | Stub loop time |
| --- | ---: | ---: | ---: | ---: | ---: |
| g2 | 10 | 30 | 7 | 0 | 1.931 s |
| g3 | 5 | 15 | 5 | 0 | 0.831 s |
| abl | 2 | 6 | 2 | 0 | 0.396 s |
| g2x | 10 | 30 | 7 | 0 | 1.745 s |

All zero-fault rows passed the unchanged team oracle. Oracle failures under
injected faults are saved outcomes, including explicit stub repair abstentions;
they do not measure model performance. No invalid rows were silently excluded.
Each directory contains `runs.jsonl`, a manifest and unchanged team-generated
JSON/CSV tables. Primary runs use the Qwen3.5 4B profile; g2x uses Qwen3 8B settings.

`replay/` contains all 81 rows again, reproduced offline from the dedicated
SQLite caches. Those rows are **replays, not 81 additional independent samples**.
Run IDs, outcomes, stores, fault records, spec versions and logical token totals
match. All replay LLM calls are cache hits and new-inference tokens are zero.
Primary and secondary g2 schedules pair exactly. Verify the saved evidence with:

```powershell
tmp/python313/python.exe results/phase6_stubbed_dev_20261105/verify.py
```

The original source was isolated in `tmp/phase6-final-assembly` using
`python -m typedflow.experiments.assemble --out-dir tmp/phase6-final-assembly`.
Each experiment was invoked separately with `--mode stub`, then `--mode
offline-stub`; caches were shared within a profile. No branch was merged.
Per-run manifests record base HEAD `d6aadbcf557ea5c32444d21631873cece80a0684`,
team ref `64e965c3508cea3b72fb3e6f6b84d4a6cc684cba`, exact copied team file hashes,
actual combined source hash, and pinned Sherpa source provenance. The base HEAD
alone does not describe the uncommitted Phase 6 source; use these source hashes.

Stub loop times exclude process/import setup and cannot estimate live full-grid
wall time. Manifests deliberately leave that estimate null. Live profiles,
generation/repair quality, actual prompt fit/token costs, hardware timing,
three-repetition significance and authorized frozen full grids remain pending.
See `docs/EXPERIMENT_INTEGRATION.md` for fresh-path reproduction, exact live smoke
and dev commands, integration prerequisites and the G3/E3 budget-reuse issue.
