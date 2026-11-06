# TypedFlow

Phase 1 prototype for G2-03 Dynamic Workflow Generation for LLM-based AI Agents.
The proposed system combines workflow contracts, validation, execution, and
budget-aware runtime repair. This repository contains the initial executable
baseline and feasibility evidence, not the complete proposed research system.

## Start here

- [Current status and what is left](PENDING.md), [handoff to Raahim](docs/HANDOFF_RAAHIM.md), [progress log](PROGRESS.md)
- [Baseline setup and reproduction](typedflow-baseline/README.md)
- [Revised Phase 1 report](docs/TypedFlow_Phase1_Revised.docx)
- [Primary Gemini 3.5 Flash-Lite run](typedflow-baseline/results/live_gemini_35.json)
- [Development task manifest](typedflow-baseline/data/live_tasks.json)
- [Frozen 200-task WorfBench selection](typedflow-baseline/data/worfbench/manifest.json)

## Run offline tests

Python 3.11 or later is required. The baseline has no third-party runtime dependencies.

```powershell
cd typedflow-baseline
python -m unittest discover -s tests -v
python scripts/run_baseline.py
```

For a live Gemini run, copy `typedflow-baseline/.env.example` to
`typedflow-baseline/.env`, fill in your own API key locally, and follow the baseline
README. Credentials are not included in this repository.

## Recorded evidence

On October 15, 2026, Gemini 3.5 Flash-Lite generated and executed correct workflows
for all five development tasks on the first attempt. The recorded batch used
five model calls and 17 local tool calls; mean model-request latency was 2.163
seconds. Raw prompts, responses, token metadata, workflow graphs, execution traces,
and exact-output checks are preserved in the primary results file.

These are five synthetic development tasks in one domain, not a held-out
benchmark or proof of improvement. Secondary model runs and failed endpoint
diagnostics are retained and labeled in the baseline README.

The WorfBench structural evaluation subset is now materialized: 200 distinct
tasks, 50 per scenario family, selected with seed 4015 from upstream revision
`38a6455557128dffceae9a08ffd745f04a4a9d03`. Its manifest records all selected IDs,
source-file hashes, and the task-file hash. The separate held-out sources are
excluded. See [selection and reproduction instructions](typedflow-baseline/data/worfbench/README.md).
Selection is complete; model generation and WorfEval scoring on these 200 tasks
have not been run. These tasks are separate from the five-task live pilot.

## Current scope and limitations

Implemented: workflow data classes, structural validation, local tools, execution
traces, predefined retry/fallback recovery, deterministic tests, and native Gemini
and Ollama live-model runners.

Planned: complete input/output type enforcement, versioned graph repair, fault
injection, budget-aware recovery, Sherpa integration, and WorfBench evaluation.
The report distinguishes current evidence from these planned contributions.

The Word report is a revision for group review, not an unchanged final submission.
Its three remaining review comments have been addressed and removed. Students
must write the final prose as required by the course, verify supervisor repository
access, and export the required PDF.
Each member should make genuine contributions; this upload does not establish
individual member contributions.

## Phase 2: TypedFlow (typed workflow generation, validation, repair)

The Phase 2 package lives at the repo root (`typedflow/`); `typedflow-baseline/` stays untouched as Phase 1 evidence. See `CONTEXT.md` for the full plan and `PROGRESS.md` for status.

```bash
uv venv --python 3.11 .venv && uv pip install -e ".[dev]"   # or: python3.11 -m venv .venv && pip install -e ".[dev]"
.venv/bin/pytest                                              # offline, no API keys
.venv/bin/python -m typedflow.tasks.crm_builder               # rebuild data/tasks/crm/{dev,test}.jsonl
.venv/bin/typedflow validate typedflow/baselines/manual/crm_refund_eligibility.json \
    --task <(sed -n 1p data/tasks/crm/dev.jsonl)              # static validation (V001-V070)
```

| Package | Contents |
|---|---|
| `typedflow/spec` | `tfsm/1` and `tfdag/1` JSON Schemas + pydantic models |
| `typedflow/validator` | `tfsm.py` / `tfdag.py` validators, definite assignment (`dataflow.py`), type rules (`types.py`) |
| `typedflow/catalog` | tool registry, shared data tools, `domains/crm`, `domains/product`, `domains/toy_weather` (few-shot only) |
| `typedflow/generator` | prompts, format repair, one guided regeneration, few-shot examples |
| `typedflow/compiler` | `dag_to_tfsm` |
| `typedflow/tasks` | CRM and product templates/builders (each 25 tasks: 5 dev, 20 test, 2 infeasible); shared builder explicitly rejects missing scheduling |
| `typedflow/baselines/manual` | hand-written CRM and product TFSMs (sanity-tested against the validator and tools) |
| `typedflow/eval` | independent oracle, metrics, paired bootstrap/McNemar, offline CSV summaries, failure sampling, official-prompt WorfBench S0/S1 and scoring bridge |

Local model profiles and the matched-attempt experiment amendment are in
`configs/models.yaml` and [the amendment](docs/EXPERIMENT_AMENDMENTS.md).
See [evaluation integration](docs/EVALUATION_INTEGRATION.md) and
[Track A prerequisites](docs/TRACK_A.md) before running experiments. Runtime,
provider/cache and scheduling integration are still pending; the Phase 1
recorded evidence above does not establish Phase 2 results.
