# TypedFlow — Project Context for Claude Code

> **Read this whole file before writing code.** It is the single source of truth for what we build, how it is evaluated, and in what order. If something in the code or another doc conflicts with this file, this file wins. If something is genuinely undecided, stop and ask a human rather than guessing.

---

## 0. Ground rules for Claude Code

**Pre-freeze amendment approved 2026-11-03:** read `docs/EXPERIMENT_AMENDMENTS.md`
with this file. It supersedes the model allocation below: local Qwen3.5 4B is
primary and local Qwen3 8B is secondary; paid APIs are disabled by default.
The original one-shot H1 comparison is retained, with matched two-attempt
unguided/guided diagnostic controls added to isolate validator feedback.
Exact model profiles are pinned in `configs/models.yaml`. This amendment takes
precedence wherever the original DeepSeek/Qwen2.5 allocation conflicts with it.

1. **Never modify evidence files.** Treat `results/live_gemini_35.json` and everything under `results/` from Phase 1 as read-only. New runs always write to new paths.
2. **Never tune on test tasks.** Prompts, budgets, guards and task hardening may only use the `dev` split. After the freeze tag (§11, D6), anything that changes behaviour gets a new system version (`v2`) and is reported separately.
3. **Do not write paper prose.** The course runs Turnitin AI-writing detection, and the paper must be in the students' own words. You may produce tables, figures, numbers, LaTeX table code and bullet-point *notes* for the authors, but not paragraphs meant for the paper.
4. **Every claim needs a run.** Never put a number in a README or table unless it comes from a `runs.jsonl` produced by `typedflow.eval`.
5. **Determinism first.** Tools are local Python functions with fixtures, there are no live web APIs in the primary experiments, and temperature is always 0.
6. **Small commits by the owning member** (§12). Every member needs meaningful Git history, so don't squash.
7. Use Python ≥ 3.11, `pydantic` v2, `jsonschema` (Draft 2020-12) and `pytest`. Keep the code typed and add docstrings to public functions.

---

## 1. What the project is (one paragraph)

**Course:** AI4015 Agentic AI, FAST-NUCES, Fall 2026. **Seed:** *G2: Dynamic Workflow Generation for LLM-based AI Agents* (supervisor: Meemon Khan). **Team:** Raahim Ibrar (lead), Abdul Basit, Moiz Ansari.

[Sherpa](https://github.com/Aggregate-Intellect/sherpa) runs LLM agents on **hand-written state machines**. These are JSON `states` and `transitions` built on `pytransitions`, with `BaseAction`s attached to transitions and a `Belief` key-value memory. Hand-writing a state machine for every task is slow and can't adapt. **TypedFlow** adds an LLM layer on top of Sherpa that:

1. **Generates** a typed Sherpa state machine from `{objective, inputs, allowed tools with JSON Schemas, output schema}`.
2. **Validates** it statically, with one feedback-guided regeneration if it fails.
3. **Executes** it in Sherpa against deterministic local tools.
4. **Monitors** runtime failures and **repairs** the state machine locally (retry / patch / replan / fallback / abstain) under an explicit budget, re-validating every new version before it resumes.

We then measure task success, reliability, robustness and cost across **two LLMs**, **three application domains** and **two workflow representations**, and compare against the base paper's approach, hand-written workflows and free-form agents.

### What the official documents require (non-negotiable)

From the G2 seed:
- Explore **representations** LLMs can generate (we compare Sherpa state machines with DAGs).
- **Construct / extend / repair** workflows at runtime (construct and repair are core; extend is a stretch goal, §9.6).
- Evaluate **task success, reliability, robustness across different LLMs and scenarios**.
- **Integrate into the Sherpa codebase** and contribute back (§4.3).
- Scope refinement: a typed workflow language, execution semantics, failure recovery, and benchmarks against static planners and contemporary agent frameworks.

From the course statement:
- A base paper is required and the work must build on or compare against it. Ours is **WorfBench**, ICLR 2025, A*.
- **3 research gaps.**
- **Gap-wise experiments against the base paper on the same data and metrics.**
- Ablations, failure analysis, cost/latency/reliability metrics.
- A reproducible repo with tests, history from all members, and one-command reproduction.
- A 6–8 page IEEE paper, Turnitin reports, live demo and viva.

---

## 2. Research framing (frozen from Phase 1)

**Base paper:** Qiao et al., *Benchmarking Agentic Workflow Generation* (WorfBench / WorfEval), ICLR 2025.

| Gap | Statement | Component that addresses it | RQ / Hypothesis |
|---|---|---|---|
| **Gap 1: Typed executability** | WorfBench scores structural similarity to a gold graph. A structurally similar graph can still be non-executable (wrong tools, missing args, type mismatches, dangling refs). | Typed spec (TFSM), static validator (§7), one guided regeneration (§8.3) | **RQ1:** Does typed validation plus one guided regeneration improve executability? **H1:** It raises the executable-workflow rate by ≥ 20 pp over one-shot generation (primary model, executable suite, 0 % faults). |
| **Gap 2: Recovery under typed tool faults** | Generated workflows are fixed before execution and can't adapt when tools fail or schemas drift. Flow and DyFlow adapt, but not under typed external-tool contracts with matched fault schedules. | Fault injector, runtime monitor, local repair controller (§9) | **RQ2:** Does failure-localised repair improve task completion under controlled faults? **H2:** At 25 % fault rate, TypedFlow raises task success by ≥ 15 pp over no repair **and** recovers ≥ 50 % of recoverable failures. |
| **Gap 3: Cost of contract-safe repair** | Repair and replanning cost tokens and calls. Search and scheduling papers study cost, but not budgeted repair of typed executable workflows. | Budgeted controller (§9.5) | **RQ3:** Does budget-aware repair keep most of the benefit at lower cost? **H3:** Budgeted repair stays within 5 pp of unbounded repair success while using ≥ 20 % fewer recovery tokens **or** tool calls. |

**Secondary analysis (not a 4th gap; reported under Gap 1):** representation choice. Sherpa state machine (`tfsm/1`) vs DAG (`tfdag/1`) is compared on parse, validity and success rates, broken down by whether a task needs a branch or loop.

Hypothesis thresholds are research targets. If they aren't met, we report that honestly. That is a valid result.

---

## 3. Architecture

```
 Task (objective, inputs, allowed_tools+schemas, output_schema)
        │
        ▼
 ┌──────────────┐  spec JSON   ┌───────────────┐ invalid (errors+hints) ┌─────────────┐
 │  Generator   │────────────▶ │   Validator   │──────────────────────▶ │ Regenerate  │ (max 1)
 │ (LLM, §8)    │◀─────────────│   (§7)        │◀───────────────────────│  (LLM)      │
 └──────────────┘              └──────┬────────┘                        └─────────────┘
                                      │ valid
                                      ▼
                          ┌──────────────────────┐   calls   ┌────────────────────────┐
                          │ Compiler → Sherpa SM │──────────▶│ Tool sandbox + Fault   │
                          │ + TypedFlowAgent     │◀──────────│ injector (§6, §9.1)    │
                          │ (GuardedPolicy, §5)  │  outputs  └────────────────────────┘
                          └─────────┬────────────┘
                                    │ events / exceptions
                                    ▼
                          ┌──────────────────────┐ success/terminal ┌──────────────┐
                          │ Runtime monitor §9.2 │─────────────────▶│ Oracle §10.4 │
                          └─────────┬────────────┘                  └──────────────┘
                                    │ failure record
                                    ▼
                          ┌──────────────────────┐  patched spec v(n+1)
                          │ Repair controller    │──────────▶ Validator ──▶ resume (§9.4)
                          │ (LLM, budget §9.5)   │──abstain──▶ terminal "abstained"
                          └──────────────────────┘
 Everything above writes to Versioned State + Trace (§10.6). Supervised mode: human approves each patch.
```

---

## 4. Repositories and setup

### 4.1 Layout

- **Sherpa fork:** fork `Aggregate-Intellect/sherpa` into the team's GitHub account and pin to commit `2f75736ceb9df790b81154432c556c91f4d7bb65` (2026-08-18). Work on branch `typedflow-integration`.
- **TypedFlow repo:** the existing `muhammad-moiz-ansari/typedflow`. It depends on the fork via `pip install -e ../sherpa/src`. Also pin in `pyproject.toml` as `sherpa-ai @ git+https://github.com/<team>/sherpa@<sha>#subdirectory=src`.
- **First task:** inspect the existing `typedflow-baseline/` directory. That means `scripts/run_live_model.py`, `data/live_tasks.json`, `data/evaluation_cases.json`, the 4 tests and the classes `Node`, `Workflow`, `TraceEvent`, `ExecutionResult`. Migrate what's reusable into the new layout, including the HTTP client code from the Phase 1 Gemini adapter (as a base for the OpenAI-compatible adapter) and the 4 catalog tools, and **keep the old directory and its results untouched** as Phase 1 evidence.

### 4.2 Target structure of the typedflow repo

```
typedflow/
  spec/            tfsm_schema.json, tfdag_schema.json, models.py (pydantic), patch_schema.json
  catalog/         registry.py, schemas (per tool), alternates, revisions
    domains/
      product/     tools.py, fixtures.json
      crm/         tools.py, fixtures.json
      scheduling/  tools.py, fixtures.json
      toy_weather/ tools.py, fixtures.json      # few-shot examples ONLY, never evaluated
    common.py      shared data tools (filter/sort/take/count/sum)
  validator/       tfsm.py, tfdag.py, worfbench.py, codes.py, dataflow.py, types.py
  compiler/        tfsm_to_sherpa.py, dag_to_tfsm.py, guards.py, refs.py
  runtime/         agent.py (TypedFlowAgent), policy.py (GuardedPolicy), monitor.py, faults.py
  repair/          controller.py, patch.py, invalidation.py, budget.py
  generator/       generator.py, prompts/ (*.md templates), format_repair.py
  llm/             base.py, openai_compat.py (DeepSeek API and local Ollama), cache.py, pricing.py
  baselines/       react_sherpa.py, react_langgraph.py, manual/ (hand-written TFSM per template)
  tasks/           templates/ (one file per template, with reference solver), build_tasks.py
  eval/            run.py, systems.py, metrics.py, stats.py, tables.py, failure_sampler.py
  worfbench/       s0_s1.py (wraps official WorfBench prompt + WorfEval)
  cli.py           `typedflow` entry point
app/inspector.py   Streamlit inspection UI
configs/           models.yaml, budgets.yaml, experiments/*.yaml
data/
  worfbench/       manifest.json, evaluation_tasks.jsonl  (EXISTING, frozen)
  tasks/{product,crm,scheduling}/{dev,test}.jsonl
results/<exp_id>/  runs.jsonl, summary.json, tables/, figures/
tests/
Makefile           `make test`, `make reproduce`, `make tables`
```

### 4.3 Sherpa integration and upstream contribution

Use Sherpa's real classes:
- `sherpa_ai.memory.state_machine.SherpaStateMachine`: wraps `transitions.Machine`, takes `states`, `transitions`, `initial`, `action_map`, and uses `update_transition(trigger, source, dest, conditions, action)`.
- `sherpa_ai.memory.belief.Belief`: `set(key, value)` / `get(key)` with dot paths, plus `state_machine` and `internal_events`.
- `sherpa_ai.actions.base.BaseAction` / `ActionArgument(name, type, description, source="agent"|"belief", key)`. `__call__` runs input validation, `execute`, then stores the result at `output_key` in the belief.
- `sherpa_ai.policies.base.BasePolicy` / `ReactStateMachinePolicy` / `ReactPolicy`.
- `sherpa_ai.agents.base.BaseAgent`: `run()`, `num_runs`, `stop_checker`.
- `sherpa_ai.models.sherpa_base_chat_model.SherpaChatOpenAI`: a `ChatOpenAI` subclass that accepts any OpenAI-compatible `base_url`.

**Known Sherpa bug, fix it in the fork on D1:** `SherpaStateMachine.explicit_transitions` is a **class-level mutable `set()`** that `add_explicit_transitions` mutates. Every instance therefore shares triggers, so generating many state machines in one process leaks triggers between them. Fix it by assigning `self.explicit_transitions = set()` at the start of `__init__`, and add a regression test that two instances don't share triggers. This is upstream PR #1.

**Planned upstream PRs (end of Phase 2):**
1. The `explicit_transitions` fix plus a test.
2. `sherpa_ai/memory/sm_spec.py`: load and validate a JSON state-machine spec with an action registry (generic part of §5 and §7).
3. `sherpa_ai/policies/guarded_policy.py`: a deterministic first-enabled-transition policy (§5.3).

Keep TypedFlow-specific code (repair, faults, eval) in the typedflow repo.

**Scope limit:** flat states only. `SherpaStateMachine` defaults to `transitions.Machine`, not `HierarchicalMachine`, so `children` states are out of scope for v1.

### 4.4 Models (`configs/models.yaml`)

| Key | Provider / endpoint | Model id | Use |
|---|---|---|---|
| `deepseek` (primary) | DeepSeek API, OpenAI-compatible, `https://api.deepseek.com` (usable directly from Sherpa / LangGraph through their OpenAI-compatible chat models) | Exact model id to be read from the DeepSeek API docs at setup (expected `deepseek-chat`) and recorded here, together with the date | All experiments |
| `qwen` (second) | **Local** Qwen2.5-7B-Instruct run by Raahim through an OpenAI-compatible local server (e.g. Ollama at `http://localhost:11434/v1`, or llama.cpp / vLLM) | Record the exact local tag, quantization and server version here (expected Ollama `qwen2.5:7b-instruct`) | Required cross-model runs; no API cost, but results must be reproducible from the committed cache because only Raahim's machine runs it |

- Settings: `temperature: 0`, max output tokens 1,500 for generation and repair, JSON mode when supported (OpenAI-style `response_format: {"type":"json_object"}` for DeepSeek and for the local server if it supports it, otherwise prompt-only plus the format-repair step). Local Qwen concurrency is low (1-2 workers); budget wall-clock time instead of dollars.
- Record whether a `seed` parameter is supported and pass `seed = hash(rep)` when it is.
- Keys go in `.env` (`DEEPSEEK_API_KEY`; the local server needs none, only `QWEN_BASE_URL`), which is git-ignored. Provide `.env.example`.
- **Pricing:** `llm/pricing.py` stores USD per million input/output tokens per model, with the source URL and the date checked. DeepSeek: read the current price (cache-hit and cache-miss input, output) from the DeepSeek pricing page at setup and record the date; do not guess. Local Qwen: $0 in dollars; record tokens and latency only.
- **Cache:** `llm/cache.py` is a SQLite cache keyed by `sha256(provider, model, messages, params, rep_index)`. `rep_index` is in the key so repetitions are independent calls. The cache exists for resumability and offline reproduction. Never reuse a response across different reps.
- **Token accounting:** every LLM call records `{purpose: generate|regenerate|format_repair|repair|policy, in_tokens, out_tokens, latency_ms, model}` from provider usage metadata.

---

## 5. The workflow language

### 5.1 `tfsm/1`: TypedFlow State Machine (main representation)

```json
{
  "spec_version": "tfsm/1",
  "name": "refund_eligibility",
  "inputs": { "email": {"type": "string"}, "order_id": {"type": "string"} },
  "initial": "start",
  "states": [
    {"name": "start", "description": "Nothing known yet"},
    {"name": "have_customer", "description": "Customer record loaded"},
    {"name": "have_order", "description": "Order loaded"},
    {"name": "have_policy", "description": "Refund policy for tier loaded"},
    {"name": "done", "terminal": "success"},
    {"name": "not_eligible", "terminal": "success"},
    {"name": "abstain", "terminal": "abstained"}
  ],
  "transitions": [
    {"id": "t1", "trigger": "lookup_customer", "source": "start", "dest": "have_customer",
     "description": "Find customer by email",
     "action": {"tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "output_key": "customer"}},
    {"id": "t2", "trigger": "load_order", "source": "have_customer", "dest": "have_order",
     "action": {"tool": "get_order", "args": {"order_id": {"ref": "input.order_id"}}, "output_key": "order"}},
    {"id": "t3", "trigger": "load_policy", "source": "have_order", "dest": "have_policy",
     "action": {"tool": "get_refund_policy", "args": {"tier": {"ref": "customer.tier"}}, "output_key": "policy"}},
    {"id": "t4", "trigger": "compute", "source": "have_policy", "dest": "done",
     "guard": {"all": [{"ref": "order.days_since_delivery", "op": "<=", "value": {"ref": "policy.window_days"}}]},
     "action": {"tool": "compute_refund",
                "args": {"amount": {"ref": "order.total"}, "pct": {"ref": "policy.max_refund_pct"}},
                "output_key": "result"}},
    {"id": "t5", "trigger": "reject", "source": "have_policy", "dest": "not_eligible",
     "action": {"tool": "make_ineligible_result", "args": {"reason": {"const": "outside_window"}}, "output_key": "result"}}
  ],
  "output": {"ref": "result"},
  "limits": {"max_visits_per_state": 3, "max_steps": 30}
}
```

**Semantics:**
- **Belief namespace:** task inputs live at `input.<name>`. Each action stores its tool output at `output_key`. Output keys are unique per spec, except that alternative branches may write the same key (as `t4` and `t5` both write `result`).
- **Argument values:** exactly one of `{"const": <json>}` or `{"ref": "<dot.path>"}`. Paths may index lists with integers (`items.0.id`). Templates and expressions are not allowed in args.
- **Guards:** `null` / absent means true. Otherwise there's a combinator `{"all":[...]}`, `{"any":[...]}`, `{"not": g}` or an atom `{"ref": path, "op": OP, "value": const-or-{"ref"}}` where OP ∈ `== != < <= > >= exists not_exists len== len> len<`. `exists` / `not_exists` take no `value`.
- **Terminal kinds:** `success`, `failed`, `abstained`. Terminal states have no outgoing transitions. Reaching a `success` terminal returns `belief.get(output.ref)` as the final answer.
- **Transition selection (deterministic):** in the current state, consider outgoing transitions **in declaration order** and fire the first one whose guard is true. If none is enabled, the runtime failure is `no_enabled_transition`.
- **Loops:** allowed. A state entered more than `max_visits_per_state` times causes the runtime failure `loop_limit`. More than `max_steps` transitions in total causes `step_limit`.
- **Optional `recovery` metadata per transition:** `{"retryable": bool, "fallback_tool": str|null}`. The generator may fill it in; the E1 baseline (§9.6) uses it.

### 5.2 `tfdag/1`: DAG representation (comparison and base-paper style)

```json
{
  "spec_version": "tfdag/1",
  "inputs": {"email": {"type": "string"}},
  "nodes": [
    {"id": "n1", "tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "deps": []},
    {"id": "n2", "tool": "list_orders", "args": {"customer_id": {"ref": "n1.customer_id"}}, "deps": ["n1"]}
  ],
  "output": {"ref": "n2.orders"}
}
```

Refs use the node id as the belief key. There are no guards or loops. `compiler/dag_to_tfsm.py` turns a DAG into a linear TFSM: nodes are taken in stable topological order (ties broken by id), node *k* becomes transition `s_k → s_{k+1}` with `output_key = node.id`, and the last state is `done` (success). **Both representations then run through the same executor**, which keeps the comparison fair.

### 5.3 Compiling to Sherpa (`compiler/tfsm_to_sherpa.py`)

- For each transition with an `action`, create `BoundToolAction(BaseAction)` with `name = f"act_{id}"`, `output_key` from the spec, and `args` as `ActionArgument(source="belief", key=...)` for refs. Consts are bound at construction. `execute()` calls the tool through the **catalog + fault injector** (§6, §9.1), then validates the output against the tool's declared output schema (§9.2).
- For each guard, create a callable `guard_{id}(belief) -> bool` from `compiler/guards.py`.
- Build `SherpaStateMachine(name, states=[{"name", "description"}...], initial, action_map={...})` and call `update_transition(trigger, source, dest, conditions=guard, action=BoundToolAction)` for each transition in order.
- `runtime/policy.py` `GuardedPolicy(BasePolicy)`: from `belief.get_actions()`, select the **first** enabled action in declaration order. It makes no LLM call. (Sherpa's own `ReactStateMachinePolicy` is used only by the free-form baseline.)
- `runtime/agent.py` `TypedFlowAgent(BaseAgent)` uses Sherpa's `Belief`, the compiled `SherpaStateMachine` and `GuardedPolicy`. Override `run`/`async_run` only to (a) wrap each action call with the monitor, (b) enforce visit and step limits, (c) call the repair controller on failure, and (d) hot-swap the state machine after a validated patch (rebuild the SM, `machine.set_state(resume_state)`, keep the belief minus invalidated keys).

---

## 6. Tool catalog and domains

### 6.1 Tool definition

Each tool is a Python function plus metadata, registered in `catalog/registry.py`:

```python
@tool(name="get_customer", domain="crm",
      input_schema={"type":"object","required":["email"],"properties":{"email":{"type":"string"}}},
      output_schema={"type":"object","required":["customer_id","name","tier"],
                     "properties":{"customer_id":{"type":"string"},"name":{"type":"string"},
                                   "tier":{"type":"string","enum":["basic","gold","platinum"]}}},
      alternates=["lookup_customer_backup"], side_effect=False, revision=1)
def get_customer(email: str) -> dict: ...
```

- All tools are **deterministic**, read from `fixtures.json`, and have no network access.
- **Side-effecting tools** (`create_ticket`, `book_meeting`) write to an in-memory store that is reset per run, and must be **idempotent**: the same args return the same id without creating a duplicate. That makes retries safe.
- About 50 % of tools in each domain have a declared alternate with the **same input and output contract** (needed for `unavailable` / `persistent_error` recovery).
- Each tool can have a `revision=2` output schema used by the `schema_drift` fault: one required field is renamed, e.g. `price → unit_price`.
- `catalog.describe(tool, revision="live")` returns the schema currently in force. The repair controller sees the live schema.
- **Fixed "now":** `2026-11-02T09:00:00+05:00` for every date computation.

### 6.2 Shared data tools (`catalog/common.py`, available in every domain)

`filter_items(items, field, op, value)`, `sort_items(items, field, order)`, `take_top(items, k)`, `count_items(items)`, `sum_field(items, field)`, `pluck(items, field)`. They have strict schemas: `items` is an array of objects and `field` is a string.

### 6.3 Domains (one owner each; see §12)

| Domain | Owner | Domain tools (≈ 7–9 each; final names are the owner's decision, frozen at D6) |
|---|---|---|
| **product** (existing) | Raahim | Reuse the 4 existing catalog tools from `typedflow-baseline`, then add: `search_products(category, max_price)`, `get_product(product_id)`, `get_reviews(product_id)`, `check_stock(product_id, city)`, `convert_currency(amount, from, to)` (+ alternates for 2) |
| **crm** | Basit | `get_customer(email)`, `list_orders(customer_id)`, `get_order(order_id)`, `get_refund_policy(tier)`, `compute_refund(amount, pct)`, `make_ineligible_result(reason)`, `create_ticket(customer_id, category, priority)`, `list_tickets(customer_id)`, `escalate_ticket(ticket_id)` (+ alternates for 4) |
| **scheduling** | Moiz | `get_timezone(person)`, `get_calendar(person, date)`, `intersect_free_slots(calendars, duration_min, work_start, work_end)`, `convert_timezone(time, from_tz, to_tz)`, `get_room_availability(date, start, duration_min)`, `book_meeting(attendees, start, duration_min, room)`, `list_meetings(person, date)` (+ alternates for 3) |
| **toy_weather** | anyone | 3 tools. Used **only** for few-shot examples in prompts, so no evaluated domain leaks into a prompt. |

Each domain must include at least one **decoy tool**: a similar name with a different, incompatible contract (e.g. `get_order_summary` returns a string). This tests whether the generator respects types.

### 6.4 Tasks (`data/tasks/<domain>/{dev,test}.jsonl`)

**Construction:** each domain has **5 templates × 5 instances = 25 tasks**. Instance 1 of each template goes to `dev` (5 per domain, 15 total); instances 2–5 go to `test` (20 per domain, **60 total**). Instances are sampled from fixtures with seed `4015`.

Per domain, the templates must cover:
- **Difficulty:** 1 easy (2–3 tool calls), 2 medium (4–6 calls), 2 hard (7+ calls).
- **Branching:** at least 2 templates with `requires_branch: true` (a guard-dependent path or a loop such as "check next slot until one is free").
- **Infeasibility:** 2 of the 20 test tasks per domain are **infeasible** (a required capability is missing from `allowed_tools`). Their expected result is to abstain. That's 6 infeasible tasks in total.

Each template file in `tasks/templates/` contains:
1. The objective text with placeholders.
2. A parameter sampler.
3. A **reference solver**: plain Python that calls the tools directly and computes `expected`. It must be independent of any state machine.
4. A compare spec.

Task record:

```json
{"task_id": "crm_refund_eligibility_03", "domain": "crm", "split": "test",
 "template": "refund_eligibility", "difficulty": "medium", "requires_branch": true, "feasible": true,
 "objective": "Customer ana@example.com asks for a refund on order O-1042. Decide if it is within her tier's refund window and, if so, compute the refund amount.",
 "inputs": {"email": "ana@example.com", "order_id": "O-1042"},
 "allowed_tools": ["get_customer", "get_order", "get_order_summary", "get_refund_policy", "compute_refund", "make_ineligible_result", "filter_items"],
 "output_schema": {"type": "object", "required": ["eligible", "refund_amount"],
                   "properties": {"eligible": {"type": "boolean"}, "refund_amount": {"type": "number"}}},
 "expected": {"type": "answer", "value": {"eligible": true, "refund_amount": 84.5}},
 "compare": {"eligible": "exact", "refund_amount": "abs_tol:0.01"},
 "expected_side_effects": []}
```

For infeasible tasks: `"feasible": false, "expected": {"type": "abstain"}`.

Compare modes: `exact`, `abs_tol:x`, `set` (unordered list equality), `ordered`, `subset_keys`. Side effects are compared against the final in-memory store.

**Manual (hand-written) state machines:** `baselines/manual/<template>.json` holds one TFSM per template, parameterised by `input.*`. That's 15 files. **Sanity test:** every manual SM must pass the validator and reach `expected` on all 25 instances at 0 % faults. This also proves the tasks are solvable.

**Ceiling check (D6):** run G1-A (§10.2) with the primary model on `dev`. If its executable rate is **> 80 %**, harden the templates by adding decoys, lengthening chains and adding type traps, then re-check before freezing. H1 can't be tested if the baseline is already near 100 %, and the Phase 1 pilot was already 5/5.

---

## 7. Static validator (owner: Basit)

`validator/tfsm.py` → `validate(spec, task, catalog_revision) -> ValidationReport`, where the report is `{valid: bool, errors: [Issue], warnings: [Issue]}` and each `Issue = {code, severity, json_pointer, message, hint}`. `hint` is a short, actionable sentence that gets fed back to the regenerator.

| Code | Check |
|---|---|
| V001 | JSON parses and validates against `tfsm_schema.json` (Draft 2020-12) |
| V010 | State names unique |
| V011 | `initial` exists and isn't terminal |
| V012 | Every transition `source` / `dest` exists |
| V013 | Trigger unique per source |
| V014 | Transition ids unique |
| V020 | At least one `success` terminal |
| V021 | Terminal states have no outgoing transitions |
| V022 | Every non-terminal state has ≥ 1 outgoing transition |
| V030 | Every state reachable from `initial` (BFS) |
| V031 | From every reachable non-terminal state, some terminal is reachable (no trap states) |
| V032 | No unconditional infinite loop: in every strongly connected component (Tarjan) with ≥ 1 internal edge, there must be an edge leaving the SCC, and at least one internal edge must be guarded |
| V033 | No shadowed transitions: an unguarded transition must be the **last** outgoing transition of its state |
| V040 | `action.tool` exists in the catalog |
| V041 | `action.tool` is in `task.allowed_tools` |
| V042 | All required args present |
| V043 | No unknown args |
| V044 | Each `const` arg validates against the param schema |
| V045 | Each `ref` root is `input.<declared input>` or some transition's `output_key` |
| V046 | **Definite assignment:** a ref'd key is assigned on **every** path from `initial` to the transition's source (algorithm below) |
| V047 | The ref path exists in the producer's output schema (walk `properties` / `items`; integer path segments need `type: array`) |
| V048 | Type compatibility between the resolved schema and the param schema (rules below). With multiple producers, every producer must be compatible. |
| V050 | Guard refs pass V045–V048. Ordering ops need number operands; `len*` needs an array or string; `==` / `!=` need the same primitive type. |
| V060 | For every `success` terminal, `output.ref` is definitely assigned there and its schema is compatible with `task.output_schema` |
| V070 | `limits` within bounds (`1 ≤ max_visits_per_state ≤ 10`, `1 ≤ max_steps ≤ 60`) |

**V046 algorithm (must-analysis, iterative fixpoint):**
- `IN[initial] = {input.*}`; `IN[s] = ALL_KEYS` for every other state.
- `OUT[t] = IN[t.source] ∪ {t.output_key}`.
- `IN[s] = ⋂ OUT[t]` over transitions `t` with `t.dest == s`.
- Iterate until nothing changes.
- A ref with root key `k` used on transition `t` is OK iff `k ∈ IN[t.source]`. Guards on `t` are checked the same way, against `IN[t.source]`.

**V048 type rules:**
- Same JSON type is OK. `integer → number` is OK; `number → integer` is not.
- Nothing implicitly converts to `string`.
- `array`: check item schemas recursively.
- `object`: the param's `required` keys must be a subset of the producer's guaranteed properties.
- `enum` producers are compatible with a `string` param.
- If the producer schema is missing, that's an error, not a pass.

**DAG validator** (`validator/tfdag.py`): V001 (DAG schema), unique ids, deps exist, acyclic (Kahn), V040–V048 with the rule "a ref root must be a transitive dep or an input", and V060.

**WorfBench validator** (`validator/worfbench.py`, used by S1): WorfBench's output format is checked with structural checks only. Inspect the official repo for the exact node/edge format first. Checks: parses, node list non-empty, edge endpoints in range, acyclic, every node on a START→END path, and (function-calling family only) each node names a tool from the task's tool list.

**Tests (required):** for every code, one minimal failing fixture and one passing fixture in `tests/validator/fixtures/`, plus property tests showing manual SMs are valid.

---

## 8. Generator

### 8.1 Prompt (`generator/prompts/generate_tfsm.md`; a DAG twin exists)

Fixed sections, in this order:
1. Role: "You design typed state-machine workflows for the Sherpa framework."
2. The full `tfsm/1` spec rules (§5.1) in compact form.
3. **Two few-shot examples from `toy_weather` only.**
4. The task: objective, inputs with types, the `allowed_tools` list with full input/output JSON Schemas, and the `output_schema`.
5. "If the tools cannot achieve the objective, return a spec whose initial state transitions to an `abstained` terminal."
6. "Return only JSON."

The prompt is stored as a file. Its sha256 is logged per run.

### 8.2 Format repair

If the output doesn't parse as JSON, make **one** `format_repair` call ("Return the same content as valid JSON only"). That call counts toward tokens.

### 8.3 Guided regeneration (Gap 1 component)

If the validator reports errors, make **exactly one** `regenerate` call. It contains the original prompt, the invalid spec, and a list of `code: message — hint` (at most 15 issues). Validate again. If it's still invalid, the run ends as `invalid_plan`: never executed, task success = 0.

### 8.4 Infeasible tasks

A spec whose `initial` goes straight to an `abstained` terminal counts as **abstention**, which is correct for infeasible tasks. Abstaining on a feasible task counts as a failure.

---

## 9. Runtime: faults, monitor, repair, budget (owner: Moiz)

### 9.1 Fault injector (`runtime/faults.py`)

Fault classes and how recoverable each one is (frozen definitions):

| Class | Effect | Persistence | Recoverable by |
|---|---|---|---|
| `timeout` | Raises `ToolTimeout` | That call only | retry |
| `malformed_output` | Returns a non-schema-conforming value (truncated dict / string) | That call only | retry |
| `schema_drift` | Tool switches to output schema `revision=2` (one required field renamed) for the rest of the run | Persistent | patching downstream refs to the new field |
| `unavailable` | Raises `ToolUnavailable` before the call | Persistent for that tool | swapping in the alternate tool **iff one exists**; otherwise the correct behaviour is abstain |
| `persistent_error` | Raises a generic `ToolError("500")` | Persistent for that tool | same as `unavailable`, but harder to diagnose |

Per-run recoverability is computed after the run: a run is **recoverable** iff every injected fault was recoverable by the definitions above.

**Schedule (paired across systems):**
- For the *k*-th invocation of tool `T` in run `(task_id, rep)` at rate `r`: let `u = H("fault", seed, task_id, rep, T, k) ∈ [0, 1)`, where H is sha256 → float.
- Inject if `u < r`. The class is `CLASSES[H("class", ...) mod 5]`.
- Persistent faults stay active once triggered.
- `seed = 4015`. Rates: `{0, 0.10, 0.25, 0.50}`.
- Systems that call tools in different orders see different realised faults, so log every realised fault and report realised counts per system.

### 9.2 Runtime monitor (`runtime/monitor.py`)

Wraps every action. It validates tool output against the **declared** schema and classifies failures into:

- `tool_timeout`
- `tool_unavailable`
- `tool_error`
- `output_schema_violation`: output fails the declared schema **and** the live schema
- `schema_drift`: output fails the declared schema but passes the live revision
- `ref_resolution_error`
- `no_enabled_transition`
- `loop_limit`
- `step_limit`
- `budget_exhausted`

It emits a `FailureRecord`: `{class, transition_id, state, tool, args, error, declared_schema, live_schema, observed_output}`.

### 9.3 Repair controller (`repair/controller.py`)

**Input context (bounded):**
- The failure record.
- The **graph neighbourhood**: the failing transition, its source and dest states, the transitions that produce its refs, and the transitions downstream of it (up to depth 2).
- The live schemas of involved tools and their alternates.
- The last 5 trace events.
- The remaining budget.
- The full current spec, **only** if it is ≤ 4,000 characters; otherwise the neighbourhood only.

**Output (JSON, validated against `spec/patch_schema.json`):**

```json
{"decision": "retry|patch|replan|fallback|abstain",
 "reason": "short text",
 "patch": [
   {"op": "replace_action", "transition_id": "t3", "action": {...}},
   {"op": "replace_arg", "transition_id": "t4", "arg": "amount", "value": {"ref": "order.unit_price"}},
   {"op": "set_guard", "transition_id": "t4", "guard": {...}},
   {"op": "add_state", "state": {...}},
   {"op": "add_transition", "after_id": "t2", "transition": {...}},
   {"op": "remove_transition", "transition_id": "t5"}
 ]}
```

**What each decision does:**
- `retry`: re-invoke the same call. No LLM call; costs one tool call.
- `fallback`: deterministically replace the tool with its declared alternate. No LLM call.
- `patch`: apply the ops (`repair/patch.py`, pure functions), producing spec version *n+1*, then **validate** it. If it's invalid, one more controller call is allowed (if the budget permits) with the validator errors. If that fails too, revert to version *n* and abstain.
- `replan`: regenerate the whole spec with the generator prompt plus a failure summary, validate it, and restart from `initial` with an empty belief (inputs only).
- `abstain`: go to terminal `abstained`.

Every spec version is stored with a JSON diff against its predecessor.

### 9.4 Invalidation and resume (`repair/invalidation.py`)

Let **C** be the set of transitions changed or added by the patch.
- **Invalidated keys:** the `output_key` of every transition in C, plus the `output_key` of every transition reachable forward from any transition in C. Delete them from the belief.
- **Resume state:** walk the executed trace backwards and find the **earliest** executed transition whose output key was invalidated or which is in C. Resume at its `source` state. If there isn't one, resume at the failing transition's source.
- Log `recomputed_transitions` = the number of transitions executed again after the resume.

### 9.5 Budget (`repair/budget.py`, `configs/budgets.yaml`)

| Budget | Default (TypedFlow) | Unbounded (E3) |
|---|---|---|
| Repair LLM calls (controller + replan) | 2 | 10 (safety ceiling) |
| Total tool calls per run | 20 | 60 |
| Additional recovery tokens (in + out) | 4,000 | 40,000 |

Before every recovery step, the controller receives the remaining allowance. A proposed step that would exceed it results in **abstain**. Gap 3 caps are `{0, 1, 2, 4, 10}` repair calls. Caps are frozen at D6.

### 9.6 Systems (`eval/systems.py`)

All executable-track systems share the tools, fault schedule, executor, oracle and model settings.

| ID | Representation | Generation | Static validation + regen | Runtime recovery | Role |
|---|---|---|---|---|---|
| **B0** | tfdag | WorfBench-style prompt (DAG of tool calls, adapted to our catalog) | No | None | **Base-paper approach on our data** |
| **G1-A** | tfsm | TypedFlow prompt | No | None | Gap 1 control |
| **G1-A-dag** | tfdag | TypedFlow prompt | No | None | Representation comparison |
| **G1-B-dag** | tfdag | TypedFlow prompt | Yes | None | Representation comparison |
| **E0** | tfsm | TypedFlow prompt | Yes | None | Gap 2 "no repair" |
| **E1** | tfsm | same | Yes | Fixed: retry once, then declared alternate, else fail | Simple recovery / static-planner style |
| **E2** *(stretch)* | tfsm | same | Yes | Full replan only (budget = unbounded) | Replan comparison |
| **E3** | tfsm | same | Yes | LLM local repair, unbounded budget | Gap 3 upper reference |
| **TF** | tfsm | same | Yes | LLM local repair, default budget | **Full TypedFlow** |
| **M0** | tfsm (hand-written) | — | — | None | Manual workflow, no repair |
| **M1** | tfsm (hand-written) | — | — | Same as E1 | Manual workflow with standard retry/fallback |
| **R-S** | — | — | — | Free-form `ReactPolicy` Sherpa agent with the same tools as actions, `num_runs = 20` | Free-form agent (Sherpa) |
| **R-L** | — | — | — | LangGraph `create_react_agent` with the same tools, recursion limit 40 | Contemporary framework |

Note: **E0 = G1-B at the generation stage.** Its validated plan is G1-B's output.

**Plan reuse (required for pairing and cost):** the initial plan for `(task, model, rep, generation config)` is generated **once** and reused by every system and fault rate that shares that generation config (E0, E1, E2, E3, TF all reuse the same validated initial plan). Only recovery differs between them.

### 9.7 Supervised mode and the product

- **CLI:** `typedflow run --domain crm --objective "..." --inputs '{...}' --model deepseek [--supervised] [--show]`. It prints the validation report, the Mermaid `stateDiagram-v2` of each spec version, the live trace, and the final result.
- `--supervised` asks `y/n` before applying any patch. Rejecting a patch means abstain.
- `typedflow validate spec.json --task task.json` and `typedflow inspect results/<exp>/runs.jsonl --run <id>` also exist.
- `app/inspector.py` (Streamlit): pick a run and see the spec versions as Mermaid diagrams side by side, the diffs, the trace timeline, failures, the repair decisions and the cost. This is the demo UI for Phase 3.

### 9.8 Stretch: "extend"

`typedflow extend spec.json "also escalate if refund > 100"` uses the same patch machinery with an extension prompt and is validated identically. Evaluate it on 10 hand-written extension requests (product + crm) by checking whether the extended spec validates and the oracle passes. Do this only if time remains after D11.

---

## 10. Evaluation

### 10.1 Track A: structural, base paper (owner: Raahim)

- **Data:** the frozen 200-task WorfBench subset in `data/worfbench/` (revision `38a6455557128dffceae9a08ffd745f04a4a9d03`, 50 per family, seed 4015, manifest hashes). Seal-Tools and InterCodeSQL stay excluded.
- **S0:** the official WorfBench graph-generation prompt and representation, unchanged.
- **S1:** S0 plus the WorfBench validator (§7) plus one guided regeneration.
- **Scoring:** the **official WorfEval implementation** from the WorfBench repo. Do not reimplement it. Record its commit and its node-matching model and threshold.
- **Grid:** 200 tasks × {S0, S1} × {deepseek, qwen} × 3 reps.
- **Report:** parse-failure rate, f1_chain, f1_graph (as WorfEval defines them), regeneration rate, per family and overall, plus tokens and latency.
- **This is the "base paper result" row for Gap 1** on the base paper's own data and metrics. Never pool Track A and Track B numbers.

### 10.2 Track B: executable (main contribution)

Use the 60 test tasks (§6.4). Each condition is run for 3 repetitions.

**Core experiments, run in this priority order:**

| Exp id | Purpose | Systems | Models | Fault rates | Reps | Runs |
|---|---|---|---|---|---|---|
| `g1` | Gap 1 + representations | B0, G1-A, G1-A-dag, G1-B-dag, E0 | deepseek, qwen | 0 | 3 | 60×5×2×3 = 1,800 |
| `g2` | Gap 2 | B0, E0, E1, E3, TF | deepseek | 0, .10, .25, .50 | 3 | 3,600 |
| `g2x` | Gap 2 cross-model | B0, E0, E1, E3, TF | qwen | 0, .25 | 3 | 1,800 |
| `g3` | Gap 3 budget sweep | TF with caps {0,1,4}; caps {2,10} reused from g2 | deepseek | .25 | 3 | 540 |
| `base` | Manual and free-form references | M0, M1, R-S, R-L | deepseek | 0, .25 | 3 | 1,440 |
| `abl` | Ablations | TF−validator (no static validation/regen), TF−history (no trace events in controller context) | deepseek | .25 | 3 | 360 |

**Stretch:** E2 in `g2`, `base` with qwen, `extend`.

Ablation mapping, which reuses existing systems instead of extra runs:

| Ablation | Comparison |
|---|---|
| Remove runtime repair | E0 vs TF |
| Local repair → full replan | E2 vs TF *(stretch)* |
| LLM repair decision → fixed retry/fallback | E1 vs TF |
| Remove budget | E3 vs TF |
| Remove static validator | `abl` |
| Remove failure history | `abl` |

Concurrency is configurable (default 8 workers) with exponential backoff on 429 errors. Dollar cost now comes only from DeepSeek API calls (local Qwen is free but slow); the old US$25–40 estimate assumed Gemini pricing and must be recomputed from DeepSeek's current prices before running anything. Use a hard spend cap and record the actual figure.

### 10.3 Metrics (`eval/metrics.py`; exact definitions)

| Metric | Definition |
|---|---|
| `parse_rate` | Runs whose initial output parses and passes V001 (after ≤ 1 format repair) / runs |
| `contract_valid_rate` | Runs whose final pre-execution spec passes the full validator / runs |
| `regen_rate` | Runs that needed regeneration / runs |
| `executable_rate` | At 0 % faults: runs that reach any terminal without a runtime failure / runs |
| `task_success` | Runs where the oracle passes (§10.4) / runs. **The primary metric.** Correct abstention on an infeasible task counts as success. |
| `recovery_rate` | Among runs with ≥ 1 realised fault **and** recoverable = true: those with task success / those runs. Also reported per fault class. |
| `correct_abstention` | Infeasible-task runs ending `abstained` / infeasible-task runs |
| `false_abstention` | Feasible-task runs ending `abstained` / feasible-task runs |
| `unsafe_completion` | Runs ending `success` with an oracle fail (a wrong answer delivered confidently) / runs |
| Cost | `in_tokens`, `out_tokens` and `usd` (all LLM calls, split by purpose), `llm_calls`, `tool_calls`, `repair_calls`, `recovery_tokens`, `wall_ms`, `patch_ops`, `recomputed_transitions`, `spec_versions` |
| Breakdowns | By domain, difficulty, `requires_branch`, fault class, model |

### 10.4 Oracle (`eval/oracle.py`)

The oracle passes iff:
- the terminal kind matches the expectation (`success` for answer tasks, `abstained` for abstain tasks), **and**
- the final output validates against `task.output_schema`, **and**
- every compared field passes its compare mode, **and**
- `expected_side_effects` match the final store.

Reaching a terminal is **not** success by itself.

### 10.5 Statistics (`eval/stats.py`, declared in advance)

- **Point estimate:** the mean over all runs of a condition (60 tasks × 3 reps).
- **95 % CI:** paired bootstrap over **task ids** with 10,000 resamples. Each resample takes all reps of the sampled tasks. Seed 4015.
- **Paired significance between two systems:** compute a per-task binary outcome as "success in ≥ 2 of 3 reps", then run McNemar's exact test.
- **Hypotheses:**

  | Hypothesis | Test |
  |---|---|
  | H1 | E0 vs G1-A on `executable_rate` (deepseek, 0 %) |
  | H2 | TF vs E0 on `task_success` (deepseek, 25 %), plus TF `recovery_rate` ≥ 0.5 |
  | H3 | TF vs E3 success difference ≤ 5 pp **and** a ≥ 20 % reduction in mean `recovery_tokens` or `tool_calls` (deepseek, 25 %) |

- Report effect sizes (pp differences) with CIs, and never only p-values.
- Report realised fault counts per system to expose any pairing imbalance.

### 10.6 Run logging (`results/<exp_id>/runs.jsonl`, one line per run)

```
run_id, exp_id, system, model, representation, task_id, domain, rep, fault_rate, seed,
git_sha, sherpa_sha, catalog_revision, prompt_sha256 {generate, regenerate, repair},
spec_versions: [{version, spec, diff_from_prev, validation_report, created_by: generate|regenerate|repair|replan|fallback}],
trace: [{ts, step, state, transition_id, tool, args, output | error, fault_injected, failure_class, decision}],
outcome: {terminal, final_output, oracle_pass, abstained, end_reason},
faults_realised: [{tool, k, class, recoverable}], recoverable,
cost: {llm_calls_by_purpose, in_tokens, out_tokens, usd, tool_calls, repair_calls, recovery_tokens, wall_ms, patch_ops, recomputed_transitions}
```

Also write `summary.json` (metrics per condition with CIs) and `tables/*.csv|.tex`.

### 10.7 Tables and figures (`eval/tables.py`)

1. **Gap-resolution table** (required by the course):

   | Gap | Method / component | Base paper result | Our result | Addressed? |
   |---|---|---|---|---|
   | 1 | Validator + regen | S0 (Track A) and B0 (Track B, 0 %) | S1 and E0 | Fully / Partially / Not |
   | 2 | Local repair | B0 at 25 % | TF at 25 % | Fully / Partially / Not |
   | 3 | Budgeted repair | B0 and E3 (success + cost) | TF | Fully / Partially / Not |

   The "Addressed?" column is computed from the hypothesis thresholds: **Fully** = threshold met and CI excludes 0; **Partially** = improvement with CI excluding 0 but below threshold; **Not** = otherwise.
2. Track A table.
3. Representation table (tfsm vs tfdag × requires_branch).
4. Success vs fault rate line chart (Gap 2).
5. Success vs cost frontier across budget caps (Gap 3).
6. Ablation table.
7. Per-fault-class recovery table.
8. Cross-model table.
9. Baselines table (M0, M1, R-S, R-L vs TF).

### 10.8 Failure analysis (`eval/failure_sampler.py`)

- For TF, E0, B0 and R-L, sample 10 failed runs each (seeded), stratified by domain.
- Export each one as Markdown: objective, spec versions as Mermaid, trace, failure classes, repair decisions.
- Humans label each with a taxonomy, starting from: `wrong_tool`, `type_mismatch`, `missing_step`, `bad_guard`, `repair_wrong_fix`, `repair_over_budget`, `should_have_abstained`, `false_abstain`, `drift_misdiagnosed`. Keep labels in `results/failure_labels.csv`.

### 10.9 "Improvement based on observed failures" (course requirement)

After `g1` and `g2` complete on the frozen system (**v1**):
1. Analyse failures on **dev only**.
2. Make targeted fixes (prompt hints, validator hints, controller context) and tag the result **v2**.
3. Run `g2` for TF-v2 at 25 % once on test.
4. Report v1 and v2 side by side and state honestly that v2 was informed by v1's failure analysis.

### 10.10 Reproducibility

- `make reproduce` runs `python -m typedflow.eval.run --config configs/experiments/core.yaml --offline` from the committed cache and then `python -m typedflow.eval.tables --exp core`. It should rebuild every table without API keys.
- `make live EXP=g2` reruns an experiment with real API calls.
- Commit the LLM cache (`results/cache.sqlite`) if it's under 100 MB; otherwise publish it as a GitHub release asset.

---

## 11. Phase 2 plan (15 days; set `START_DATE` in `configs/plan.yaml`)

| Day | Raahim | Basit | Moiz | Exit check |
|---|---|---|---|---|
| D1 | Fork Sherpa, pin, fix `explicit_transitions` + test; restructure repo; migrate baseline | `tfsm_schema.json`, `tfdag_schema.json`, pydantic models | LLM adapters (DeepSeek and local-Qwen via OpenAI-compatible), , cache, token accounting, pricing | `make test` green; one DeepSeek and one local Qwen call logged |
| D2 | Product domain tools + fixtures + templates | Validator V001–V033 + fixtures; CRM tools + fixtures | Scheduling tools + fixtures | Unit tests per tool |
| D3 | WorfBench S0 pipeline + WorfEval run on 10 tasks | Validator V040–V070 (dataflow, types) + tests | Compiler + `GuardedPolicy` + `TypedFlowAgent` | A manual SM executes end-to-end in Sherpa |
| D4 | Task builder + reference solvers (all domains); manual SMs for product | Generator prompts (tfsm, tfdag, toy few-shot), format repair, regeneration; manual SMs for CRM | Fault injector + monitor; manual SMs for scheduling | All 15 manual SMs pass the sanity test |
| D5 | S1 + WorfBench validator; baselines R-S, R-L | B0 prompt; DAG→TFSM compiler; `typedflow validate` CLI | Repair controller, patch ops, invalidation, budget | TF recovers a hand-made drift fault in a unit test |
| D6 | **Dev pilot + ceiling check + harden; FREEZE** (`git tag v1-freeze`: tasks, prompts, budgets, seeds) | ← all | ← all | Freeze tag pushed |
| D7 | Run Track A (S0/S1 × 2 models × 3 reps) | Run `g1` | Run `g2` | Raw runs present |
| D8 | Run `base` | Run `g2x` | Run `g3`, `abl` | All core runs present |
| D9 | Metrics, stats, tables (§10.5–10.7) | Representation and Gap 1 analysis | Gap 2/3 analysis, plots | Gap-resolution table filled |
| D10 | Failure sampling + labelling (all) | ← | ← | `failure_labels.csv` |
| D11 | v2 fixes on dev → TF-v2 run (§10.9) | Upstream PRs #2/#3 to the Sherpa fork | Streamlit inspector + supervised mode | v2 numbers; PRs opened |
| D12 | Stretch (E2, qwen baselines, extend) **only if D1–D11 done** | README, install docs, config docs | Demo script, recorded demo backup | `make reproduce` from a clean clone works |
| D13–14 | **Paper written by the students** (Claude Code only provides tables, figures and notes) | ← | ← | Draft complete |
| D15 | Turnitin similarity + AI-writing reports, final repo clean-up, submit | ← | ← | Submission |

**Cut order if behind schedule:**
1. Stretch items.
2. The `.10` / `.50` fault rates in `g2` (keep 0 and .25).
3. R-S (keep R-L).
4. qwen in `base`.

**Never cut:** g1, g2 at {0, .25}, g2x, g3, Track A, abl.

---

## 12. Ownership

- **Raahim:** WorfBench pipeline (Track A), product domain, task builder, baselines R-S/R-L, experiment orchestration, Sherpa fork admin.
- **Basit:** spec schemas, **validator** (all codes, dataflow, types), CRM domain, generator prompts/regeneration, DAG compiler, `validate` CLI, upstream PR for spec loader + validator.
- **Moiz:** LLM adapters/cost, compiler/runtime/policy, fault injector, monitor, repair controller, budget, scheduling domain, Streamlit inspector.
- **Everyone:** paper sections, failure labelling, understanding the whole system (the viva may ask anyone anything).

---

## 13. Testing requirements (`tests/`, run in GitHub Actions, no API keys)

- **Validator:** one pass and one fail fixture per code; manual SMs all pass.
- **Compiler:** a TFSM becomes a Sherpa SM with the right triggers; guards evaluate correctly; DAG→TFSM topological order is stable.
- **Runtime:** deterministic transition selection; loop and step limits; the `explicit_transitions` isolation regression test.
- **Faults:** same seed gives the same schedule; persistence semantics; recoverability labelling.
- **Repair:** each patch op; invalidation and resume on a 5-state example; budget exhaustion leads to abstain.
- **Oracle:** each compare mode; side-effect matching; abstention cases.
- **Metrics/stats:** a synthetic `runs.jsonl` produces known metric values; bootstrap returns a CI that contains the true value on a toy case.
- **Integration:** an LLM stub (fixed responses from fixtures) runs TF end-to-end on 3 tasks with injected faults.

---

## 14. Assumptions made (confirm with supervisor; the plan doesn't change unless they object)

1. Generating Sherpa state machines and executing them **inside a Sherpa fork**, with upstream PRs, satisfies "contributing to the Sherpa project."
2. Deterministic guarded transition selection (no LLM at each step) is an acceptable execution semantics for Sherpa workflows. LLM involvement is in generation and repair.
3. Flat (non-hierarchical) state machines are enough for v1.
4. The Phase 1 gaps and hypotheses stay as submitted. The state-machine representation is an implementation refinement, not a change of research question.
