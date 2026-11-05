# Phase 4: validated recovery, versioning and budgets

Recovery is opt-in. The existing `run_workflow(...)` call without a controller
retains Phase 2/3 behavior. All policies use the same real Sherpa execution loop:

```python
from typedflow.repair.budget import BudgetLimits
from typedflow.repair.controller import RepairController
from typedflow.runtime.agent import run_workflow

# llm implements generator/llm_protocol.py, e.g. the local OllamaAdapter.
result = run_workflow(spec, task["inputs"], task=task,
                      recovery_controller=RepairController(llm),
                      budget_limits=BudgetLimits.load("configs/budgets.yaml", "TF"))
record = result.to_dict()
```

Use `RepairController(mode="none")` for an explicit no-repair control with the
same run-wide tool ceiling, and `RepairController(mode="fixed")` for one retry
followed by a compatible declared alternate. These require no LLM. No-repair
runtime failures remain failures, not deliberate abstentions. Fixed-policy
exhaustion without a fallback fails; exhausted budgets and unsafe replay abstain.
The model policy also abstains when a blocking fault has no declared alternate.

## Decisions and validation

The controller supports `retry`, `fallback`, `patch`, `replan` and `abstain`.
Timeout/malformed failures get one deterministic retry per transition/tool.
Blocking faults or repeated transient failures try a declared compatible
alternate. These paths make no model call. A model decision is schema-checked
against `typedflow/spec/patch_schema.json`; no response is evaluated as code.

The patch schema and pure patch module implement `replace_action`, `replace_arg`,
`set_guard`, `add_state`, `add_transition` (inserts after a specified transition),
and `remove_transition`. Unknown targets or malformed operations fail without
mutating the original spec. Every candidate is fully statically validated against
the task and each tool's current live schema, then compiled into a new native
machine before installation. One model proposal with validation feedback is
allowed after a rejection, subject to the same run-wide budget. Rejected
candidates and reports remain in `recovery_decisions`; the active workflow and
belief remain intact.

Recovery permits task-listed tools and compatible registered alternates of those
tools. It does not permit arbitrary catalog tools. Task input contracts cannot
change. The live catalog is a read-only run-local view; global catalog schemas
are not modified.

## Bounded context and replanning

Model repair sees the failure record, relevant graph neighborhood, live schemas
and alternates, remaining budget, and at most five trace events. The neighborhood
includes the failing transition, its source/destination, direct ref producers and
two downstream levels. The full compact spec is included only up to 4,000
characters. A history event's duplicate current failure record references the
already-provided `failure` object. JSON is compactly serialized without removing
schema or failure information. `include_history=False` removes only history for
the planned ablation. Budget preflight refuses oversized requests; it does not
truncate prompts.

Replanning uses the generator's task prompt and current live schemas, plus the
failure. Its call has purpose `replan` and shares the controller-call/token caps.
It receives no expected answer, compare target, side-effect oracle or reference
solver. Only validated TFSMs are installed. A replan retains task inputs only in
the new belief; it retains the injector, actual tool counts, failure history,
write ledger and budget.

## Invalidation and resume

Patches invalidate old/new output keys of changed or removed transitions and all
forward descendants in the union of old/new graphs. Resume starts at the source
of the earliest affected successfully executed transition, or the failing source
if no prior execution is affected. Unaffected belief keys remain. State/output
structure changes conservatively invalidate all transition outputs. Added states
and actionless transitions are handled by the same validation and resume path.

Actual repeated successful transitions are counted as `recomputed_transitions`:
previous transition IDs, or identical resolved tool/argument calls across a
replan. Failed calls remain in tool-attempt accounting. Transition-attempt and
visit limits are run-wide during recovery; retries, patches and replans cannot
reset or enlarge the initial limits. This prevents repeated failures bypassing
the workflow ceiling.

## Budgets and usage

`configs/budgets.yaml` uses JSON-compatible YAML:

| Profile | Controller + replan calls | All tool attempts | Recovery input + output tokens |
|---|---:|---:|---:|
| TF | 2 | 20 | 4,000 |
| E3 | 10 | 60 | 40,000 |

`BudgetLimits.load(..., repair_calls=cap)` supports 0, 1, 2, 4 and 10 while
preserving that profile's other limits. Cap zero means no recovery LLM calls;
deterministic retry/fallback can still use the remaining tool allowance. The
experiment owner must confirm this interpretation before freezing the sweep;
cap zero is not silently equated with the no-repair control.

Calls count before provider invocation, including failures. Default preflight
estimates input tokens from UTF-8 request bytes divided by three plus message
overhead, and reserves the configured estimated output cap (the adapter profile's
cap when available). A tokenizer estimator can be supplied. This is an estimate,
not measured usage or proof that a prompt fits either local model. Actual provider
usage is recorded even if it exceeds the estimate/cap, and further recovery stops
after an overrun. Missing usage stops recovery rather than treating it as free.
Tool caps are checked before invocation and before advancing the fault schedule.

`recovery_calls` preserves purpose, tokens, latency, model/digest, cache hit and
errors. Offline cache replay consumes the same logical run budget using original
counts, with cache hits separately labeled. Local API charges are zero; hardware
and electricity are unmeasured. `cost` covers this runtime component: recovery
LLM calls/tokens, all runtime tool attempts, wall time, applied patch ops and
recomputation. Initial generation outside this runtime must be joined by the
evaluation harness rather than inferred as zero usage.

## Safe write replay

The write ledger survives recovery. By default the actual CRM
`create_ticket`/`escalate_ticket` and scheduling `book_meeting` functions are
trusted as idempotent, verified by function identity, not just tool names.
Scheduling booking trust was added with its Phase 5 conflict/idempotency tests.
Explicit `trusted_write_tools` is an
integration hook for other audited domain implementations.

- A repeated write must retain the same tool and resolved arguments.
- Unknown write functions are not replayed after a possible execution. A rewind
  through an unknown completed write is refused before installing replacement work.
- Already-written actions cannot be removed or changed by patches.
- Replanning after an executed write abstains until a domain-specific replay
  policy exists. No global store rollback is attempted.
- Injected pre-call timeout/unavailable/error does not falsely mark a write as
  executed. Native exceptions conservatively may have followed a write.

Tests verify a real CRM ticket write followed by malformed output, recovery by
idempotent retry with exactly one final ticket, and refusal of unsafe changed,
untrusted or replanned writes. This is a conservative policy, not general
transactional recovery for arbitrary tools.

## Evidence and remaining integration

Run results include accepted `spec_versions` with diffs/reports, rejected
proposals, recovery decisions, failure records, original fault logs, outcome and
usage. Initial provided workflows have `created_by="provided"`; subsequent
versions identify patch/fallback/replan. The experiment writer must join initial
generation provenance and usage and map these records into its run envelope.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_repair.py tests/test_repair_runtime.py --basetemp tmp/phase4-focused-final
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase4-suite-final
```

The real Sherpa engine and local CRM tools execute these tests. Model decisions
use stubs, including a stub Ollama transport and SQLite offline replay. Labeled
drift-recovery JSON is saved under the focused test's scratch directory. The
existing NLTK import-time download is suppressed only in tests; the fork is
unchanged. The full suite's Windows asyncio test requires internal loopback
sockets and runs outside the restrictive sandbox.

Pending: live model repair/replan quality, exact token/context preflight and dev
prompt sizes for both pinned profiles; scheduling/product replay policies as
those domains are integrated; Raahim's oracle/run writer and matched experiment
orchestration; cap-zero interpretation and Phase 3 fault-policy agreements before
freeze; and the previously recorded upstream NLTK import issue. No experiment
grid, paid API call or live inference is part of this phase.
