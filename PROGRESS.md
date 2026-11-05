# PROGRESS — TypedFlow Phase 2

Source of truth for the plan: `CONTEXT.md`. Each member updates THEIR section (and commits it with their own work) in the same commit as the code. Branches: `dev-basit`, `dev-raahim`, `dev-moiz`; `main` only via reviewed merge.

# Basit (`dev-basit`)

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


# Raahim (`dev-raahim`) — add your progress here
- [x] Offline condition summaries/CSV with task-cluster success CIs, and seeded domain-stratified failure review bundles with blank human labels. Specialised hypothesis tables/plots and real experiment results remain pending.
- [x] Track A foundations: checked official frozen source; S0 official two-shot prompt constructor, S1 structural validation/one regeneration, frozen-input checksum verification and official scorer export/invocation. All 50 function-calling task tool lists parse from inputs. Live model/scorer runs still pending. See `docs/TRACK_A.md` for B0 differences and remaining prerequisites.
- [x] Metrics and paired statistics: conditional recovery/abstention denominators, unsafe completion, cost and realised-fault totals; task-cluster bootstrap (10,000, seed 4015), exact McNemar on three-repetition majority outcomes. Real run integration remains pending.
- [x] Runtime-independent oracle: answer schemas, all five compare modes, terminal expectations and exact final side effects. Abstention requires no answer; answer schemas apply only to answer tasks. Integration with the real runtime remains pending.
- [x] Shared task-builder CLI for product/CRM, deterministic outputs and count checks. Scheduling is an explicit pending dependency; requesting it fails before writing any files.
- [x] Five hand-authored product TFSMs with sanity tests against independent reference answers. Infeasible tasks reject forbidden capabilities and have a valid abstention control. Tests use the existing test-only interpreter, not a claimed Sherpa runtime.
- [x] Product templates and independent reference solvers: difficulty/branch coverage, deterministic split builder, two capability-missing infeasible tests; no model tuning on test tasks.
- [x] Product tools: deterministic fixtures, legacy tool migration into the new package, structured search/detail/reviews/stock/currency tools, decoy, alternates, drift contracts, and input/contract tests. Phase 1 files unchanged.
- [x] Pre-freeze configuration: two pinned local Qwen profiles, paid APIs off, sequential model execution; matched-attempt Gap 1 control specified in `docs/EXPERIMENT_AMENDMENTS.md` (implementation pending coordination).
- [x] Isolated `dev-raahim` worktree created from `c106938`; old modified checkout and Phase 1 evidence retained.
- [ ] Sherpa fork admin: team fork/shared owner decision (current fork: `basitkhvn/sherpa`)
- [x] Product domain: migrate 4 baseline tools, add `search_products`, `get_product`, `get_reviews`, `check_stock`, `convert_currency` (+ alternates for 2, decoy tool), fixtures, 5 templates with reference solvers (follow `typedflow/tasks/templates/crm_*.py`)
- [x] Manual SMs for product (`typedflow/baselines/manual/`, follow CRM files)
- [ ] `typedflow/tasks/build_tasks.py` (all domains; CRM builder exists as a model: `crm_builder.py`)
- [ ] Track A: WorfBench S0 pipeline, official WorfEval run (record commit, matching model/threshold), `validator/worfbench.py`, S1
- [ ] Baselines R-S (Sherpa ReactPolicy) and R-L (LangGraph)
- [ ] `eval/` run.py, systems.py, metrics.py, stats.py, tables.py, oracle.py, failure_sampler.py
- [x] Check `generator/prompts/b0_dag.md` against the official WorfBench prompt (differences recorded in `docs/TRACK_A.md`; prompt changes need freeze coordination)
- [ ] Runs: Track A, `base`

# Moiz (`dev-moiz`) — add your progress here
- [ ] LLM adapters (`llm/`: openai_compat for DeepSeek and local Qwen, cache, pricing, token accounting); make them satisfy `generator/llm_protocol.py`
- [ ] Scheduling domain: tools, fixtures, 5 templates, manual SMs (follow CRM)
- [ ] Compiler `compiler/tfsm_to_sherpa.py`, `runtime/policy.py` (GuardedPolicy), `runtime/agent.py` (TypedFlowAgent); Sherpa loader `sm_spec.py` in the fork can be reused
- [ ] Fault injector (`runtime/faults.py`; exceptions are in `catalog/errors.py`, drift via `catalog/registry.apply_drift`) and monitor
- [ ] Repair controller, patch ops, invalidation, budget (`repair/`)
- [ ] Streamlit inspector, supervised mode, demo script
- [ ] Runs: `g2`, `g3`, `abl`
