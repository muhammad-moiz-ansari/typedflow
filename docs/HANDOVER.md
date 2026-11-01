# Handover notes: what exists and how to plug into it

Plan: `CONTEXT.md`. Status and checklists per member: `PROGRESS.md`. Setup: `README.md`.
Rules: small commits on your own branch, one concern each, no squashing; update your section of `PROGRESS.md` with your code.

## Reusable pieces (written by Basit)
| Need | Use |
|---|---|
| Register a tool | `typedflow/catalog/registry.py` `@tool(...)`; see `catalog/domains/crm/tools.py` (alternates via `register_alternate`, drift via `drift=(old, new)`) |
| Side-effect store | `catalog/store.py` (`reset()` at the start of every run) |
| Tool errors for faults | `catalog/errors.py` (`ToolTimeout`, `ToolUnavailable`, `ToolError`) |
| Live/drifted schema | `Catalog.describe(tool, revision)`; `apply_drift(spec, output)` |
| Validate a spec | `validator/tfsm.py` / `tfdag.py` `validate(spec, task, catalog_revision)`; use `report.errors[i].render()` for prompts |
| Generate a plan | `generator/generator.py` `Generator(llm, ...).generate(task, rep)`; needs an LLM with `complete(messages, purpose, rep) -> LLMResult` (`generator/llm_protocol.py`) |
| DAG to state machine | `compiler/dag_to_tfsm.py` |
| New domain tasks | copy `tasks/templates/crm_*.py` and `tasks/crm_builder.py`; each template needs `NAME, DIFFICULTY, REQUIRES_BRANCH, OBJECTIVE, ALLOWED, OUTPUT_SCHEMA, COMPARE, candidates(), stratum(), solve()` |
| Manual SM sanity test | `tests/test_manual_crm.py` (uses the test-only interpreter `tests/helpers/mini_exec.py`; real runtime replaces it) |

## Things to know
- Spec formats are `typedflow/spec/*.json`; validator codes V001-V070 are defined in `validator/`.
- A spec with an `abstained` terminal and no `success` terminal is a valid abstention plan; an empty `nodes` list is the DAG abstention plan.
- `pluck` returns string values only (`values: array of string`).
- Do not modify `typedflow-baseline/` or its results.
- Run tests: `.venv/bin/pytest` (no API keys needed).
