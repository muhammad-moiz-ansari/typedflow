# TypedFlow

G2-03: Dynamic Workflow Generation for LLM-based AI Agents. TypedFlow generates typed workflows, validates them, executes them in pinned Sherpa, and attempts bounded recovery. Phase 1 evidence is preserved under `typedflow-baseline/`.

**Current status:** all agreed experiments and final paper preparation are complete. The [final handoff](docs/HANDOFF_RAAHIM_20261108.md) links the 10-page IEEE PDF and source ZIP. Real Turnitin similarity/AI reports and group-head submission remain. Full-60 repetition-zero correctness is 20/60 (4B) and 27/60 (8B) for validated DAG generation, versus 4/60 and 0/60 for full TF. Three repetitions cover the 15-task subset; X1 recovery is exploratory. Negative findings and incomplete repeated coverage remain explicit.

## Start here

- [Final handoff and remaining submission steps](docs/HANDOFF_RAAHIM_20261108.md)

- [Phase 2 requirements and submission blockers](docs/PHASE2_SUBMISSION_STATUS.md)
- [Generated evidence tables and source hashes](submission/evidence/README.md)
- [Experiment design](CONTEXT.md), [pending history](PENDING.md), [development log](PROGRESS.md)
- [WorfBench reproduction](docs/TRACK_A.md), [manual/LangGraph comparison](docs/BASE_COMPARISON.md), [LangGraph setup](docs/RL_BASELINE.md)
- [Dev-validation handoff](docs/DEV_VALIDATION_20261107.md), [recovery follow-up](docs/RECOVERY_FOLLOWUP_20261107.md), [freeze decisions](docs/FREEZE_DECISIONS_RAAHIM.md)
- [CLI, inspector and supervised demo](docs/SUPERVISED_DEMO.md)

## Architecture

```mermaid
flowchart LR
  T[Task and typed catalog] --> G[Model generation]
  G --> V[Schema, graph and dataflow validation]
  V -->|bounded feedback| G
  V --> C[DAG compilation or validated TFSM]
  C --> S[Sherpa execution and monitor]
  S --> O[Output and independent oracle]
  S -->|failure| R[Budgeted retry, fallback, patch or replan]
  R -->|validation and optional approval| S
  G --> L[Prompts, traces, usage and identities]
  S --> L
  R --> L
```

The oracle is excluded from prompts and candidate selection. Invalid output is retained. Scripted demos and live model evidence are distinct: a scripted patch is not successful live model repair.

## Install and configure

Python 3.11+ is required; the recorded environment uses 3.12.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev,sherpa,inspector]"
# R-L baseline only:
.venv/Scripts/python.exe -m pip install -r requirements-rl.txt
# Optional figures:
.venv/Scripts/python.exe -m pip install -e ".[analysis]"
.venv/Scripts/python.exe -m pytest -q
```

On POSIX use `.venv/bin/python`. Sherpa is pinned to fork commit `679f4fabd706cff1e4e2455807d0540b55d6f6b8` in the package extra. Official WorfBench scoring uses its separate CPU environment; see its guide.

Ollama runs at `http://127.0.0.1:11434`; no API key is needed. `configs/models.yaml` records digests, decoding and seeds. Primary: Qwen3.5 4B / 8192 context. Secondary canonical: Qwen3 8B / 4096 context, with an explicitly labelled 8192-context dev/Track A trial. Never silently substitute profiles. Large caches on the recorded laptop reside on D:. Paid APIs are disabled by default; optional credentials belong in ignored local environment files.

## Execute and inspect

```powershell
# Real runtime, scripted provider/approval: demonstration, not an experiment.
.venv/Scripts/python.exe -m typedflow.demo --out-dir tmp/my-supervised-demo
.venv/Scripts/python.exe -m typedflow.cli inspect tmp/my-supervised-demo/approved.json --show
# CPU-only reporting from committed observations:
.venv/Scripts/python.exe tools/build_submission_evidence.py
```

Use the linked CLI guide for `typedflow run`, tasks and provider settings. Runtime completion and oracle correctness are separate outcomes. Choose fresh run directories.

## Results and reproduction

| Evidence | Completed scope | Descriptive finding |
| --- | --- | --- |
| [Track A](results/track_a_reduced_20261107/README.md) | 200 tasks x S0/S1 x 2 models x 1 rep = 800 rows | 8B node F1 .627167/.625649, graph F1 .459567/.454224; 4B scoring blocked by 4 provider-invalid rows |
| [Generation dev batch](results/devbatch_20261106/README.md) | 15 dev tasks x 7 conditions x 2 models x 1 rep | E0 and G1-V2 each correct on 1/15 per model; 15 provider-invalid rows per model grid |
| [M0/M1/R-L dev comparison](results/base_dev_20261107/README.md) | 15 dev tasks x rates 0/.25 x 3 systems = 90 rows | Correct at zero faults: 15/15, 15/15, 2/15; at .25: 4/15, 7/15, 1/15; R-L has 3 provider-invalid rows |
| [Recovery follow-up](docs/RECOVERY_FOLLOWUP_20261107.md) | Controlled checks and live attempts | Retry/fallback/budget stop demonstrated; valid live patch and supervised live-proposal acceptance/rejection unproven |

Replays use zero fresh inference and are not independent repetitions. Matched first attempts are shared only where permitted. Errors and unknown usage are retained. Source/task/profile identities reject incompatible resume. Historical replay may require its recorded source snapshot; do not disable checks on a changed checkout. Follow the linked experiment guides for commands and audits. The evidence builder only reads saved records.

## Completed reduced held-out study

[Final evidence and exact replay](results/heldout420_20261107/README.md): **420 observations** on 15 predeclared test tasks, repetition 0. All 420 replay with zero fresh inference; generated-record contract errors are zero. Forty experiment-invalid observations remain. G1-B-dag solves 6/15, G1-V2 1/15; full TF solves 0/15 at both rates. Manual M0/M1 solve 15/15 without faults and 3/15 versus 5/15 at .25.

**Added 8 November 2026** on the unchanged `v1-freeze` sources: [repetition 1](results/heldout_rep1_20261108/README.md) (seed 4016; 360 model rows and 60 manual controls; exact replay, 0 contract errors): G1-B-dag 5/15, G1-V2 1/15, full TF 1/15 at each rate (`scheduling_local_time_02`, which at .25 met an injected fault and passed after one deterministic retry, not a model patch), every budget cap 1/15 from that same task, manual M0/M1 15/15 without faults and 3/15 versus 8/15 at .25. [Held-out R-L baseline](results/heldout_rl_20261108/README.md) (repetition 0, 30 rows, exact replay): 4/15 without faults and 2/15 at .25. [Repetition 2](results/heldout_rep2_20261108/README.md) (seed 4017, same design, exact replay, 0 contract errors): G1-B-dag 5/15, full TF 1/15 at each rate (the same task; at .25 no fault hit it), every cap 1/15, M0/M1 15/15 fault-free and 2/15 versus 10/15 at .25. [R-L, three repetitions](results/heldout_rl_reps_20261108/README.md): 4/15 and 2/15 in every repetition. Learned repair and a success-cost improvement are not demonstrated.

The three-repeat plan was reduced by explicit deadline instructions. The other 45 test tasks were run once per model ([4B](results/heldout_rest45_4b_20261108/README.md), [8B](results/heldout_rest45_8b_20261108/README.md); all statistics in [results/final_stats_20261108](results/final_stats_20261108/README.md)); LangGraph covers only the 15-task subset. The held-out secondary model (Qwen3 8B, [three repetitions](results/heldout_8b_20261108/README.md), trial 8192-context profile, identical outcomes each time: validated DAG 8/15, recovery systems 0/15) also ran its ablation, cap and manual grids (no recovery pass); DeepSeek was cancelled before paid inference. Raw interrupted runs are preserved and never pooled. The [paper draft](submission/README.md) includes these findings. This completes the shortened run, not every course checklist item.

## Gap-resolution table

| Gap | Component | Metric/base-paper comparison | Recorded evidence | Addressed |
| --- | --- | --- | --- | --- |
| Typed executability | Typed contracts, graph/dataflow checks and feedback | Same 200-task official S0/S1 WorfEval; executable correctness separately | Structural validity 110/200 to 137/200; graph F1 .459567 to .454224. Full-60 validated DAG correct 20/60 (4B), 27/60 (8B) | Partially |
| Runtime recovery | Monitor, retry/fallback, checked patch/replan, approval | Faulted success; no directly comparable WorfBench runtime result | Fixed recovery accounts for most X1 recovery; TF adds three cells over fixed recovery for 4B, none for 8B. X1 is conditioned/exploratory | Partially |
| Budget-aware repair | Model/tool/token caps and safe exhaustion | Compliance and success-cost trade-off; WorfBench budget result N/A | Budget enforcement works; no established end-to-end efficiency frontier | Partially |

See the paper and source-hashed statistics for scope, repetitions, invalid rows and caveats. These are not confirmatory superiority claims.

## Changes since Phase 1

The base paper and three gaps are retained. Phase 2 adds typed schemas, definite assignment, real Sherpa execution, three-domain fixed splits, monitoring, versioned repair, budgets, LangGraph controls and audited replay. The five-task Gemini feasibility pilot remains historical, not Phase 2 held-out evidence. Recorded Phase 2 development uses local Qwen profiles. Weather examples remain generation-only examples.

Track A preserves official textual prompts/scoring. Executable B0 adapts the graph prompt to the typed catalog and is not an official WorfBench result. The deadline reduction retains all 200 Track A tasks but reduces three repetitions to one; it does not satisfy the brief's repeated-run requirement. Canonical profiles and held-out data have not been silently changed. See [amendments](docs/EXPERIMENT_AMENDMENTS.md) and freeze decisions. The original experiment freeze remains at v1-freeze; the submission version is identified separately by phase2-final.

## Repository map

`typedflow/spec`, `validator`, `generator`, `compiler`: contracts and generation. `catalog`, `tasks`, `baselines/manual`: tools, fixed splits and human controls. `runtime`, `repair`: execution/recovery. `eval`, `tools`: experiments and reporting. `results`: observations and provenance. `docs`: design and handoffs. `typedflow-baseline`: preserved Phase 1 work.

## Submission

Raahim Ibrar (23i-0612), Abdul Basit (23i-0820), Moiz Ansari (23i-0523). The supplied Phase 2 deadline is **8 November 2026, 11:55 PM PKT**. The head submits the 8–10-page IEEE/ACM paper, source ZIP, both real Turnitin reports for that exact PDF and repo/release links. Create `phase2-final` for the reviewed submission version only. See the submission audit before treating this checkout as ready.
