# Remaining-work Phase 4: Gap 2/3 analysis readiness

Prepared on 7 November 2026, clean `dev-moiz` baseline `8b7f324` (the completed
Phase 3 was already committed before this session). This phase adds offline
analysis support and integration checks. It does **not** execute held-out tasks,
call/download models, select experimental policies, create a freeze or establish
H2/H3 findings. A1–A3 remain open until actual approved frozen evidence exists.

## Reporting entry point and artifacts

Use the existing team reporting CLI, extended with `--gap-analysis`:

```powershell
# In a supported prepared environment; analysis is an optional plotting extra:
python -m pip install -e ".[dev,analysis]"
python -m typedflow.eval.tables --runs results/devbatch_20261106/g2-qwen35/runs.jsonl --out-dir tmp/gap-dev-review-fresh --gap-analysis --evidence dev
```

Choose a fresh output path. `--no-plots` produces JSON/CSV without Matplotlib.
Multiple input paths are accepted, but they must form one coherent evidence set.
Do not concatenate original and replay duplicates or canonical and diagnostic
profiles under one model key. Report each existing dev experiment separately if
its provenance/configuration differs. Normal legacy condition-table behavior
remains the default without `--gap-analysis`.

The new `typedflow.eval.gaps` module reuses `audit`, `metrics.summarise`/
`breakdown`, `paired_bootstrap` and `mcnemar_majority`; it is not a new runner.

| Output | Meaning |
| --- | --- |
| `manifest.json` | Evidence category, input-row count/hash, full profiles, complete/blocked/failed status and reasons; no dev/synthetic formal conclusions |
| `audit.json` | Every input observation audited, including invalid/provider-error records; no silent exclusions |
| `gap-summary.json` / `gap-conditions.csv` | Task success, abstention, conditional recovery, observed model-recovery counts and actual cost fields per condition |
| `recovery-by-class.csv` | Realised event counts and eligible recoverable-faulted-run denominators; multi-fault runs may appear in multiple class breakdowns |
| `breakdowns.csv` | Domain, difficulty, branch requirement and model summaries **within** conditions |
| `budget-sweep.csv` | Full caps/settings; an equivalent G2 TF cap-2 reference can be projected into the G3 sweep, explicitly labelled `reused_from_condition`, not new samples |
| `cost-frontier.csv` | Conditions with observed realised faults, token-cost Pareto flag and actual mean token/tool costs; no invented recovery observations |
| `comparisons.json` | H2/H3 inputs/status, fraction and percentage-point effects, task-cluster CIs, majority McNemar, cost CIs and declared threshold diagnostics |
| Five SVG/PNG figures | Success versus fault rate, cap versus success, recovery-token frontier, tool-cost frontier and false abstention; every title labels the evidence category |

Matplotlib uses the noninteractive Agg backend. SVGs are standalone, with PNG
previews. Optional plotting dependencies were installed only under ignored
`tmp/nov7-analysis-deps` for verification, separate from runtime/UI dependencies;
canonical timezone data and model configs were not modified.

## Guards and exact hypothesis definitions

- Validate canonical record/condition/run hashes, caps, source version, row versus
  condition evidence identity, complete known usage and shared audit findings.
  Provider-invalid/unknown-usage observations block aggregation; they remain in
  the original input and audit, with the original row count/hash recorded.
- Reject duplicate run IDs, effective observation duplicates (including replay
  duplication across experiment labels), mixed source provenance and multiple
  profiles for one model key. Refuse Track A/g1 input in this Gap 2/3 path.
- Before paired inference, select exactly one condition per side and require
  identical tasks/repetitions **0/1/2**, task hashes, source, model/profile,
  split/representation, initial plan and relevant generation/fault policies.
  Mismatches or a one-rep pilot produce `not_assessed`, not a p-value.
- Compare primary-model G2 TF versus E0/E3 at .25 with the declared TF/E0/E3
  budgets. Reuse the task-cluster bootstrap, **10,000 resamples / seed 4015**, and
  exact McNemar on success in at least 2 of 3 reps. Effect fractions and pp are
  labelled; cost reduction is relative to E3 and undefined for a zero denominator.
- **H2:** at least **15 pp** task-success gain over E0 **and** recovery rate at
  least **.5** among recoverable runs with realised faults (CONTEXT's hypothesis
  table, not just its abbreviated later row).
- **H3:** absolute success difference within **5 pp** of E3 **and** at least
  **20%** lower mean recovery tokens **or** tool calls. Cost ratios are not claimed
  when recovery is unobserved. Raw success/cost CIs and majority significance are
  supplied; threshold flags alone do not assign the course's Fully/Partially/Not
  gap-resolution category or establish equivalence/non-inferiority from a p-value.
- Undefined recovery rates and model-recovery token means stay null. The actual
  all-run accounting mean may be zero, but it is not labelled a measured recovery
  cost when no recovery occurred. No-fault conditions are omitted from the
  recovery frontier with an explicit empty-plot explanation.

`--evidence synthetic` is for test fixtures, never empirical conclusions.
`--evidence dev` requires dev split and remains exploratory/descriptive, even if
three reps permit comparison diagnostics. `--evidence frozen` requires test split
and an explicitly reviewed `--freeze-manifest` with:

```json
{
  "approved": false,
  "complete_grid": false,
  "task_sha256": {},
  "condition_ids": [],
  "provenance": {},
  "model_profiles": {}
}
```

This is an intentionally **unapproved template**, not a freeze. The team must
review/approve the real complete condition grid, provenance and full model
profiles and list exactly 60 frozen task hashes. Each condition must contain all
60 tasks × 3 reps, including 20 tasks/domain. Clean, valid local-model evidence
must match the approved identities; dev/synthetic rows cannot simply be passed
as frozen. No automatic approval or tag is created. Frozen G2 comparisons must
be complete; other experiment-only reports do not invent missing H2/H3 controls.

## Resume and cap reuse integration

Canonical `eval.run.run_grid` now stores a hash of the entire planned run-ID set.
Changing tasks, source/profile, conditions or repetitions (including extending a
previous grid) is refused **before writing or provider access**. A same-plan
interruption still resumes without duplicate rows. Legacy manifests without the
plan hash require a fresh output directory; no migration edits old evidence.

The historical isolated assembler now preserves current files when the checkout
already has the canonical evaluator. Differences from its historical teammate
ref are disclosed as `integrated_overrides` with reference/copied hashes. This
avoids replacing or rejecting the new integrated reporting code just because
an older ref contains the earlier table implementation. Unintegrated conflict
handling remains strict. No branch operation is involved.

TF cap 10 is **10 calls / 20 tools / 4000 tokens**. E3 is **10 / 60 / 40000**.
Their conditions/reuse signatures are different; neither cost nor observations
may be relabelled as the other. Equivalent TF cap-2 reuse requires identical
effective settings, task/rep/source and plan identity. The sweep projection is
only a view of existing observations and never increments input sample counts.

The canonical CLI currently runs **all five G3 caps**, yielding 900 full rows.
A 720-additional-row plan requires a reviewed selection excluding G3 cap 2 and
linking equivalent G2 TF evidence. There is no `--caps` option to pretend exists.
Do not concatenate both equivalent cap-2 copies into one analysis: the strict
report refuses effective duplicates. Keep raw evidence unchanged and make any
reviewed analysis selection explicit with source hashes/reuse links.

## Current evidence inventory and limits

| Existing source | Rows | Invalid | Runs with realised faults | Interpretation |
| --- | ---: | ---: | ---: | --- |
| `results/devbatch_20261106/g2-qwen35/runs.jsonl` | 30 | 0 | 0 | One rep, generation floor; not recovery adequacy |
| `results/devbatch_20261106/g3-qwen35/runs.jsonl` | 15 | 0 | 0 | One rep, not a live cost/recovery frontier |
| `results/devbatch_20261106/abl-qwen35/runs.jsonl` | 6 | 0 | 1 | Sparse one-rep dev observation, no formal ablation conclusion |
| `results/devbatch_20261106/g2x-qwen3-8192/runs.jsonl` | 30 | 0 | 0 | Separate 8192-context secondary diagnostic, not silent canonical promotion |

The separate full g1 dev comparisons still retain provider-invalid observations;
they are not Gap 2/3 inputs or permission to ignore failed provider observations.
Controlled model-recovery failures remain in their existing evidence directories.

Saved new verification output:
`results/gap_analysis_preparation_20261107/` contains **81 explicitly fabricated
synthetic accounting/outcome fixtures**, their strict reports/plots, and a
separate descriptive report of the original 30-row G2 dev pilot. Inventory hashes
link the sources. These are not new model runs. The dev report refuses H2/H3
inference for one rep and leaves its unobserved recovery frontier empty. No
artificial successful model repair or formal hypothesis conclusion is claimed.

## Future execution and offline reproduction commands — NOT run here

Prerequisites: available authorized model host; F1–F6, secondary context and
model adequacy resolved; clean approved frozen revision/config/data/prompts/
budgets; supported Python and pinned Sherpa; fresh paths; explicit run permission.
Do not add `--allow-dirty` or `--allow-unfrozen` to bypass those gates.

The runner's experiment configuration is the current `conditions.py`, explicit
CLI flags and canonical `configs/models.yaml`/`budgets.yaml`. There is currently
no `configs/experiments/core.yaml` or Makefile in this checkout. Use the actual
entry points, not the old illustrative `make reproduce` command.

For each separately authorized grid, use the existing GPU/RAM wrapper (Windows
model host). Example G2 at the four planned rates:

```powershell
python tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 --cool-to 64 -- python -m typedflow.eval.run --exp g2 --models configs/models.yaml --model qwen35 --split test --reps 3 --rates 0 0.10 0.25 0.50 --cache results/frozen-g2-v1.sqlite --out-dir results/frozen-g2-v1 --allow-live
```

Other grid arguments to the **same guard wrapper**, with their own fresh cache
and output paths:

```powershell
python tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 --cool-to 64 -- python -m typedflow.eval.run --exp g3 --models configs/models.yaml --model qwen35 --split test --reps 3 --cache results/frozen-g3-allcaps-v1.sqlite --out-dir results/frozen-g3-allcaps-v1 --allow-live
python tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 --cool-to 64 -- python -m typedflow.eval.run --exp abl --models configs/models.yaml --model qwen35 --split test --reps 3 --cache results/frozen-abl-v1.sqlite --out-dir results/frozen-abl-v1 --allow-live
python tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 --cool-to 64 -- python -m typedflow.eval.run --exp g2x --models configs/models.yaml --model qwen3 --split test --reps 3 --rates 0 0.25 --cache results/frozen-g2x-v1.sqlite --out-dir results/frozen-g2x-v1 --allow-live
```

Counts: G2 3600, all-caps G3 900 (or reviewed additional-cap plan 720), abl 360,
G2X 1800. A team-approved rate cut requires revised counts/config identities.
The commands do not select a secondary context amendment by themselves.

Cache-only replay at the same approved revision/settings (fresh output; no
`--allow-live`), followed by audit and approved reporting:

```powershell
python -m typedflow.eval.run --exp g2 --models configs/models.yaml --model qwen35 --split test --reps 3 --rates 0 0.10 0.25 0.50 --cache results/frozen-g2-v1.sqlite --out-dir results/frozen-g2-replay-v1
python -m typedflow.eval.audit results/frozen-g2-replay-v1/runs.jsonl --json
python -m typedflow.eval.tables --runs results/frozen-g2-v1/runs.jsonl --out-dir results/frozen-g2-analysis-v1 --gap-analysis --evidence frozen --freeze-manifest results/approved-g2-analysis-manifest.json
```

Repeat the corresponding exact flags for the other experiments. A missing cache
entry never triggers inference. The native success cache alone does not recreate
uncached provider-error observations: preserve raw records/error ledgers. Exact
dev failure replay already uses `tools/replay_dev_records.py` (dev-only) and
`live_dev_acceptance.py --offline --source ...`. A general frozen failure-ledger
replay is **not claimed implemented by those dev-only tools**; if frozen provider
errors occur, keep reports blocked and resolve that shared reproduction path
before claiming full R2 completion. Do not discard/reclassify them to get a table.

## R2/R3 handoff and manual publication plan

R2 is partial: actual offline runner/audit/table commands and source-aware resume
checks work, but a complete frozen clean-clone reproduction has no dataset yet.
Any Makefile/core-config convenience wrapper and reviewed 720-row cap selection
remain integration decisions; do not claim those files/options exist.

After authorized runs, close processes that write caches, retain originals and
make a stable publication copy. Inventory the raw JSONL, config/freeze manifests,
source/task/prompt/Sherpa/model identities, cache size/SHA-256, audits, reports,
environment and exact reproduction commands. Verify the copied cache offline;
do not publish only a changing WAL database file or present replay copies as
additional independent samples. PowerShell inspection examples:

```powershell
Get-Item results/frozen-g2-v1.sqlite | Select-Object Name,Length
Get-FileHash results/frozen-g2-v1.sqlite -Algorithm SHA256
Get-FileHash results/frozen-g2-v1/runs.jsonl -Algorithm SHA256
```

R3 publication is a **manual later action**: follow the plan's <100 MB repository
cache / otherwise release-asset rule, document locations/hashes, and preserve
historical Phase 1/dev evidence. No commit, push, tag, release or upload was done
here. Model caches are not silently gitignored; `tmp/` covers plotting scratch.

## Remaining gates

Model-host live recovery/adequacy and supervised evidence L6/L8; F1–F6 and context/
output/write decisions; full authorized grids; valid frozen statistics and final
gap-resolution review; hosted CI/clean-clone R2 and manual R3 publication remain.
A1–A3 are **implementation-ready, not research-complete**. A4 human labels, A5
separate dev-informed v2, A6 student-authored paper/viva and A7 submission remain
team/human work. This phase assigns nobody new responsibilities and performs no
paper writing, model tuning, freeze or experimental execution.

## Verification commands/results

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_gap_reports.py tests/test_eval_run.py tests/test_experiment_conditions.py --basetemp tmp/nov7-phase4-acceptance-final
tmp/python313/python.exe -m pytest -q --basetemp tmp/nov7-phase4-regression-final
# In a supported environment with [analysis]:
python -m pytest -q tests/test_gap_plots.py
```

Final focused guards: 30 passed. Assembly/runner/report integration: 25 passed.
Full core suite: 649 passed, 2 optional UI/plot modules skipped. The actual plot
test passed separately using scratch Matplotlib 3.11.2 with five SVG/PNG figures;
no plotting check is claimed to have run in hosted CI. Runtime integration tests
ran with real pinned Sherpa outside the Windows asyncio sandbox limitation.

Coverage includes threshold boundaries, unknown recovery/usage, incomplete pairing
and frozen grids, profile/source/budget/Track A mixing, replay duplicates,
cap-2 projection/cap-10 mismatch, strict resume refusal without mutating saved
evidence, and the real negative dev pilot. An initial full-regression stale-ref
assembly conflict was fixed; the full rerun passed. Later final evidence guards
were confirmed by the targeted tests above.
