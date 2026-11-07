# Phase 4 offline analysis verification — 7 November 2026

This directory is **analysis preparation, not frozen research results**. No models
or task workflows were executed to produce these reports.

- `synthetic-runs.jsonl`: 81 fabricated accounting/outcome fixtures from the report
  tests. They use recognizable profile/settings structure only for contract tests;
  their success rates, tokens, faults and costs are synthetic, not observations.
- `synthetic/`: JSON/CSV and five standalone SVG/PNG figures, visibly labelled
  SYNTHETIC. Threshold/CI values verify report code and must not be cited as findings.
- `recorded-dev-g2/`: descriptive report of the unchanged 30-row saved source
  `results/devbatch_20261106/g2-qwen35/runs.jsonl`. All rows are retained. Its
  one repetition prevents H2/H3 inference; no realised faults means no observed
  recovery frontier. Empty plots explicitly say this, rather than claiming
  zero-cost recovery.
- `inventory.json`: input hashes and category labels. No cache was changed or
  new model inference performed. Report metadata/figure IDs can differ when
  rebuilt; source observations and their identity must not be silently changed.

The G3 sweep may display an explicitly labelled equivalent cap-2 reference from
G2; this reuses observations, not additional samples. Do not concatenate duplicate
effective conditions/replays into a sample. Invalid/mixed inputs produce a blocked
manifest/audit without silently dropping observations.

Rebuild to a **fresh** directory using the existing reporting CLI:

```powershell
python -m typedflow.eval.tables --runs results/gap_analysis_preparation_20261107/synthetic-runs.jsonl --out-dir tmp/rebuilt-gap-synthetic --gap-analysis --evidence synthetic
python -m typedflow.eval.tables --runs results/devbatch_20261106/g2-qwen35/runs.jsonl --out-dir tmp/rebuilt-gap-dev --gap-analysis --evidence dev
```

Use a supported environment with the optional analysis plotting extra, or add
`--no-plots` for JSON/CSV only. Full prerequisites, current evidence limits,
statistical definitions, future authorized grid commands and the manual cache
publication plan are in [the handoff](../../docs/GAP_ANALYSIS_READINESS_20261107.md).
L6/L8, F1–F6, frozen experiments and final A1–A3 conclusions remain open.
