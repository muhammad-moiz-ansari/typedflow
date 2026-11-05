# Phase 3: deterministic faults and monitoring

Fault injection runs locally at the real Sherpa tool-call boundary. It requires
no LLM, model downloads or paid APIs. By default execution stops on its first
failure. Optional Phase 4 recovery is documented in `RECOVERY.md`.

```python
from typedflow.runtime.agent import run_workflow
from typedflow.runtime.faults import FaultConfig

result = run_workflow(spec, task["inputs"], task=task,
                      fault_config=FaultConfig(task_id=task["task_id"], rate=0.25, rep=0))
record = result.to_dict()
print(record["faults_realised"], record["failures"])
```

Omit `fault_config` for zero faults. Every agent run creates a fresh injector,
monitor, call counters and persistent state; the shared catalog is not mutated.
Task identity must match the supplied task. For direct compiler use, pass one
`ExecutionMonitor` to `compile_tfsm(..., monitor=monitor)` and retain it across
manual retries/recompilation within a run. Starting a new `agent.run()` resets it.

## Reproducible schedule

Schedule version: `sha256-json-v1`. The hash bytes are SHA-256 of compact UTF-8
JSON `[namespace, seed, task_id, rep, tool_name, k]`, with `ensure_ascii=False`
and separators `(',', ':')`. `k` is the tool's 1-based attempted invocation index.
The whole digest is an unsigned big-endian integer. The default seed is 4015.

The `fault` hash divided by `2**256` is compared with the configured rate. The
implementation compares integers using the rate's exact ratio to avoid boundary
rounding. The independent `class` hash modulo 5 indexes this frozen order:

1. `timeout`
2. `malformed_output`
3. `schema_drift`
4. `unavailable`
5. `persistent_error`

System name, model and overall tool order are excluded. The same tool invocation
identity produces the same choice across systems. Permission/input/reference
failures before the sandbox do not advance the tool's counter. Injected timeouts
and blocked calls do advance it. Supported rates span [0, 1]; the planned grid
remains 0, 0.10, 0.25 and 0.50.

Tests pin this vector for `['fault',4015,'task-α',2,'get_customer',1]`:
`0fe298129fc06f03798b0c1b6bf07fcfc9499a240fc369b0422adb2d5cc2f2ba`.
The corresponding `class` digest is
`3857ce7ffff6d09617e5d0745566013bbbdf5a30d860c13bf71770e1f3cd32e2`.

## Effects, persistence and reporting

- Timeout raises `ToolTimeout` before the real function, for that invocation only.
- Malformed output calls the real function, then deterministically removes a
  required field or returns a value invalid under both declared and live schemas.
  It applies only to that invocation.
- Schema drift activates the declared revision-2 required-field rename, applies
  `catalog.apply_drift`, and remains active for that tool for the rest of the run.
- Unavailable and persistent error raise `ToolUnavailable` and `ToolError('500')`
  before the real function and remain active for the rest of the run.
- The first persistent class on a tool wins. Later invocations reapply it rather
  than drawing additional faults for the same tool. This precedence rule is
  explicit in tests and must be shared with all comparison-system adapters.

`faults_realised` logs every applied invocation, including persistent replays.
Each event contains tool, `k`, class, recoverability, persistence and `trigger_k`.
Use `k == trigger_k` to count new fault activations instead of repeated effects.
Timeout/malformed/drift are structurally recoverable. Blocking faults require a
registered declared alternate. This flag is not evidence that recovery occurred.
Run-level `recoverable` is `None` with no realised faults or an unsupported target;
otherwise it is true only if every realised fault is recoverable.

`tool_calls` counts attempted sandbox invocations; `tool_call_records` contains
args, position, observed output or error and applied faults. Traces also attach
faults and the per-tool invocation index. `fault_config` records the pairing
identity, rate and schedule version. `RunResult.to_dict()` supplies serializable
failure field names for later evaluation integration.

## Failure monitoring and side effects

The monitor checks declared and live output schemas before a BaseAction can
publish output. Declared-invalid/live-valid is `schema_drift`; invalid under both
is `output_schema_violation`. Exceptions, missing references, dead ends and limits
also produce a `FailureRecord`, with class, transition/state/tool, args, error,
declared/live schemas and observed output. `output_observed` distinguishes no
returned value from an invalid JSON null. A later budget controller can use the
same recorder for `budget_exhausted`; budgets are not implemented in Phase 3.

For write tools, failures retain before/after store snapshots and `store_changed`.
Timeout/unavailable/persistent error prevent the call. Malformed/drift may happen
after a real write. These writes are preserved, not rolled back. A focused test
retries CRM `create_ticket` through the same monitor and verifies its existing
idempotency prevents a duplicate. General safe replay and automatic retry remain
Phase 4 work. Invalid output stays out of the belief, and native state remains at
the failing transition's source.

## Decisions pending before experiment freeze

Some tools have no declared drift revision. There is no agreed team policy for
those targets. The current defensive behavior fails explicitly before calling
the tool, logs `faults_rejected`, and sets `experiment_valid=False`; it never
resamples, silently skips the fault or invents a schema. An unconstrained output
schema that cannot be made malformed also fails explicitly. Do not treat these
runs as ordinary experiment failures or exclude them silently from a denominator.

Raahim and Basit still need to confirm how unsupported targets will be handled
for the frozen experiments (e.g. extend metadata or adopt a shared skip policy).
They must also align the hash encoding/class order and persistence precedence
above across comparison systems. These are documented implementation choices,
not a claim that the team has already agreed or the experiment harness is wired.
Changes to these rules must receive a new schedule version before results are
produced; do not mix different fault semantics under one recorded condition.

## Verification

Use the supported Python/Sherpa setup in `SHERPA_RUNTIME.md`. This session's
scratch interpreter and dependencies remain under ignored `tmp/`:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_faults.py tests/test_fault_runtime.py --basetemp tmp/phase3-focused-final
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase3-suite-final
```

The full suite's Windows asyncio test needs internal loopback sockets and was
run outside the restrictive sandbox. Tests suppress only the pinned fork's
unused import-time NLTK download, as documented for Phase 2. No engine class is
mocked. Scripted drift/transient acceptance tests write labeled JSON snapshots
under the focused test's temporary directory. These are test evidence, not
benchmark runs or live-model results. Other tests exercise the real hash schedule.
