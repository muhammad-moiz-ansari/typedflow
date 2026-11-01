# PROGRESS (Basit) — branch `dev-basit`

Source of truth for the plan: `CONTEXT.md`. Update this file with every work session.

## Setup
- [x] Local repo linked to `muhammad-moiz-ansari/typedflow` (origin), branch `dev-basit` (main untouched)
- [x] Sherpa forked: `basitkhvn/sherpa`, cloned to `../sherpa`, pinned `2f75736`, branch `dev-basit`
- [x] Sherpa fix: per-instance `explicit_transitions` + regression test (pushed to fork; Sherpa memory tests pass)
- [x] Invited raahim-ibrar and muhammad-moiz-ansari as collaborators on the fork (pending acceptance)
- [x] `dev-basit` pushed to `muhammad-moiz-ansari/typedflow` (push succeeded)

## Basit's tasks (CONTEXT.md §11/§12)
- [x] D1: `tfsm_schema.json`, `tfdag_schema.json`, pydantic models (`typedflow/spec/`)
- [x] D2: validator V001–V033 + one failing fixture per code + passing base fixture
- [x] D2: CRM tools (+ decoy `get_order_summary`, 4 alternates, drift revisions) + fixtures + shared data tools (`typedflow/catalog/`)
- [x] D2: CRM templates (5 templates, reference solvers) + builder -> `data/tasks/crm/{dev,test}.jsonl` (25 tasks, 2 infeasible)
- [x] D3: validator V040–V070 (definite assignment, path walk, type compat, guards, output) with a failing case per code
- [x] D4: generator prompts (tfsm, tfdag, regenerate, format_repair), toy_weather few-shots, format repair, one guided regeneration (`typedflow/generator/`)
- [x] D4: manual SMs for CRM (5 files); sanity test: all feasible tasks reach `expected` at 0% faults; infeasible ones fail V041
- [x] D5: B0 prompt (`prompts/b0_dag.md`), DAG validator, DAG→TFSM compiler, `typedflow validate` CLI
- [x] D11: Sherpa fork `dev-basit`: `sherpa_ai/memory/sm_spec.py` (JSON SM spec loader + validator, action/condition registries) + tests; memory/policies tests pass (30). Open the upstream PR from `basitkhvn/sherpa` when ready.
- [x] D12: README section on install/usage (config docs still to extend once configs/ exist)

## Open items / decisions to confirm with the team
- `generator/llm_protocol.py` is a minimal LLM Protocol; reconcile with Moiz's `llm/base.py` adapters (wrap or replace).
- `prompts/b0_dag.md` is a WorfBench-*style* prompt; compare with the official WorfBench prompt (Raahim, Track A) before the D6 freeze.
- V020 deviation: a spec with an `abstained` terminal and no `success` terminal is accepted (needed for abstention plans, §8.4).
- DAG abstention plan = empty `nodes` list (valid without a task check).
- `tests/helpers/mini_exec.py` is a test-only interpreter and compare; the real runtime/oracle are Moiz's/Raahim's. 
- `pluck` is declared for string-valued fields (values: array of string) so ids can be type-checked into later calls.
- Ceiling check (D6): run G1-A on dev with the real primary model; harden CRM templates if executable rate > 80%.
- Sherpa is pinned in `pyproject.toml` extra `sherpa` to the fork commit; bump the sha after new Sherpa commits.
- Remaining Basit work depends on others: ceiling check (needs the real LLM adapters), g1 runs (D7), representation analysis (D9), failure labelling (D10), paper (D13-14).

## Testing
`.venv/bin/pytest` → 89 passing (spec, validator, DAG, catalog tools, manual SMs, generator, CLI).

## Notes
- Python env: `uv venv --python 3.11 .venv && uv pip install -e ".[dev]"`
- `typedflow-baseline/` is Phase 1 evidence; never modify.
