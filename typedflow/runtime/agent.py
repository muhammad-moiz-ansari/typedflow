"""Bounded, synchronous workflow execution inside the real Sherpa engine."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from threading import RLock
from typing import Any

from jsonschema import Draft202012Validator, ValidationError
from pydantic import Field
from sherpa_ai.agents.base import BaseAgent
from sherpa_ai.memory.belief import Belief

from typedflow.catalog import load_domains, store
from typedflow.catalog.registry import Catalog
from typedflow.compiler.dag_to_tfsm import dag_to_tfsm
from typedflow.compiler.refs import bind, resolve
from typedflow.compiler.tfsm_to_sherpa import compile_tfsm
from typedflow.runtime.errors import RuntimeFailure
from typedflow.runtime.faults import FaultConfig
from typedflow.runtime.monitor import ExecutionMonitor, FailureRecord
from typedflow.runtime.policy import GuardedPolicy

# The catalog store is process-global. Serialize these runs and snapshot it;
# belief, visit counters and state machines themselves remain per-run objects.
_RUN_LOCK = RLock()


@dataclass
class RunResult:
    """Runtime outcome, independent of oracle correctness; no answer on failure."""

    terminal: str
    final_output: Any
    state: str
    end_reason: str
    runtime_failure: bool
    trace: list[dict] = field(default_factory=list)
    belief: dict = field(default_factory=dict)
    final_store: dict = field(default_factory=dict)
    failures: list[FailureRecord] = field(default_factory=list)
    faults_realised: list[dict] = field(default_factory=list)
    faults_rejected: list[dict] = field(default_factory=list)
    recoverable: bool | None = None
    tool_calls: int = 0
    tool_call_records: list[dict] = field(default_factory=list)
    fault_config: dict = field(default_factory=dict)
    experiment_valid: bool = True

    def to_dict(self) -> dict:
        """Serialize snapshots with controller/evaluator failure field names."""
        value = asdict(self)
        value["failures"] = [failure.to_dict() for failure in self.failures]
        return value


def executable_spec(spec: dict) -> dict:
    """Use the existing DAG compiler, with its documented empty-DAG abstention."""
    if spec.get("spec_version") == "tfdag/1":
        if spec.get("nodes") == []:
            return {"spec_version": "tfsm/1", "inputs": deepcopy(spec["inputs"]),
                    "initial": "abstain", "states": [{"name": "abstain", "terminal": "abstained"}],
                    "transitions": [], "output": deepcopy(spec["output"])}
        return dag_to_tfsm(deepcopy(spec))
    return deepcopy(spec)


class TypedFlowAgent(BaseAgent):
    """Execute with Sherpa Belief, BaseActions and native transitions.

    Call the existing static validator separately when a condition requires it.
    Runtime permissions and input/output contracts remain enforced regardless.
    Each run starts fresh. This phase stops on a failure; repair is a later phase.
    """

    name: str = "typedflow"
    description: str = "Deterministic typed workflow execution"
    spec: dict
    inputs: dict = Field(default_factory=dict)
    catalog: Any = Field(default_factory=load_domains)
    task: dict | None = None
    fault_config: FaultConfig | None = None
    monitor: Any = Field(default=None, exclude=True)

    def create_actions(self) -> list:
        """Actions are installed on native transitions by the compiler."""
        return []

    def synthesize_output(self) -> Any:
        """Resolve the spec output without an LLM call."""
        return deepcopy(resolve(self.belief.get_dict(), executable_spec(self.spec)["output"]["ref"]))

    async def async_run(self) -> RunResult:
        """Use the same bounded execution path; tools in this phase are synchronous."""
        return self.run()

    def run(self) -> RunResult:
        """Reset run state and return outcome, trace, belief and final store copies."""
        with _RUN_LOCK:
            return self._run_locked()

    def _run_locked(self) -> RunResult:
        store.reset()
        self.belief = Belief()
        self.policy = None
        trace: list[dict] = []
        transitions: dict[str, dict] = {}
        call_args: dict = {}
        call_start = 0
        output, output_observed = None, False
        state, current, steps = "", None, 0
        config = self.fault_config or FaultConfig(task_id=self.task.get("task_id", "") if self.task else "")
        self.monitor = ExecutionMonitor(self.catalog, config)
        try:
            if self.task and self.task.get("task_id") and config.task_id != self.task["task_id"]:
                raise RuntimeFailure("invalid_fault_config", "Fault task_id must match the supplied task")
            spec = executable_spec(self.spec)
            limits = spec.get("limits", {})
            max_steps = limits.get("max_steps", 30)
            max_visits = limits.get("max_visits_per_state", 3)
            if type(max_steps) is not int or not 1 <= max_steps <= 60:
                raise RuntimeFailure("invalid_limits", "max_steps must be an integer in 1..60")
            if type(max_visits) is not int or not 1 <= max_visits <= 10:
                raise RuntimeFailure("invalid_limits", "max_visits_per_state must be an integer in 1..10")
            allowed = set(self.task["allowed_tools"]) if self.task is not None else None
            machine = compile_tfsm(spec, self.belief, self.catalog, allowed, self.monitor)
            state = machine.state
            input_schema = {"type": "object", "properties": spec["inputs"],
                            "required": list(spec["inputs"]), "additionalProperties": False}
            try:
                Draft202012Validator(input_schema).validate(self.inputs)
            except ValidationError as exc:
                raise RuntimeFailure("input_schema_violation", exc.message) from exc
            self.belief.set("input", deepcopy(self.inputs))
            self.policy = GuardedPolicy(transitions=deepcopy(spec["transitions"]))
            transitions = {t["id"]: t for t in spec["transitions"]}
            terminals = {s["name"]: s.get("terminal") for s in spec["states"]}
            visits = Counter({state: 1})
            while True:
                state, current = machine.state, None
                call_args = {}
                call_start = len(self.monitor.calls)
                if terminal := terminals[state]:
                    output = deepcopy(resolve(self.belief.get_dict(), spec["output"]["ref"])) if terminal == "success" else None
                    output_observed = terminal == "success"
                    if terminal == "success" and self.task is not None:
                        try:
                            Draft202012Validator(self.task["output_schema"]).validate(output)
                        except ValidationError as exc:
                            raise RuntimeFailure("output_schema_violation", exc.message) from exc
                    return self._result(terminal, output, state, terminal, terminal == "failed", trace)
                if steps >= max_steps:
                    raise RuntimeFailure("step_limit", f"Reached {max_steps} transitions")
                selected = self.policy.select_action(self.belief)
                if selected is None:
                    raise RuntimeFailure("no_enabled_transition", f"No enabled transition in {state}")
                current = transitions[selected.action.transition_id]
                if visits[current["dest"]] >= max_visits:
                    raise RuntimeFailure("loop_limit", f"Entering {current['dest']} would exceed {max_visits} visits")
                action = current.get("action")
                call_args = {k: bind(v, self.belief.get_dict()) for k, v in action["args"].items()} if action else {}
                if not selected.action(**selected.args):
                    raise RuntimeFailure("no_enabled_transition", f"Sherpa refused transition {current['id']}")
                steps += 1
                visits[machine.state] += 1
                event = {"step": steps, "state": state, "transition_id": current["id"], "dest": machine.state}
                if action:
                    event.update(tool=action["tool"], args=call_args,
                                 output=deepcopy(self.belief.get(action["output_key"])))
                self._attach_fault_trace(event, call_start)
                trace.append(event)
        except Exception as exc:
            if current is None and isinstance(exc, RuntimeFailure):
                current = transitions.get(exc.transition_id)
            kind = exc.kind if isinstance(exc, RuntimeFailure) else "invalid_spec" if isinstance(exc, (ValueError, KeyError, ValidationError)) else "runtime_error"
            record = self.monitor.record_failure(
                exc, transition_id=current["id"] if current else None, state=state,
                tool=current.get("action", {}).get("tool") if current else None, args=call_args,
                observed_output=output, output_observed=output_observed)
            event = {"step": steps + 1, "state": state,
                          "transition_id": current["id"] if current else None,
                          "tool": current.get("action", {}).get("tool") if current else None,
                          "args": call_args,
                          "failure_class": kind, "error": str(exc), "failure_record": record.to_dict()}
            self._attach_fault_trace(event, call_start)
            trace.append(event)
            return self._result("failed", None, state, kind, True, trace)

    def _attach_fault_trace(self, event: dict, call_start: int) -> None:
        calls = self.monitor.calls[call_start:]
        event["fault_injected"] = any(call["fault_injected"] for call in calls)
        event["faults"] = [deepcopy(fault) for call in calls for fault in call["faults"]]
        if calls:
            event["tool_call_index"] = calls[-1]["k"]

    def _result(self, terminal: str, output: Any, state: str, reason: str,
                failed: bool, trace: list[dict]) -> RunResult:
        injector = self.monitor.injector
        return RunResult(
            terminal, output, state, reason, failed, trace,
            deepcopy(self.belief.get_dict()), deepcopy(store.STORE),
            failures=deepcopy(self.monitor.failures),
            faults_realised=[event.to_dict() for event in injector.events],
            faults_rejected=deepcopy(injector.rejected), recoverable=injector.recoverable,
            tool_calls=sum(injector.counts.values()), tool_call_records=deepcopy(self.monitor.calls),
            fault_config=injector.config.to_dict(),
            experiment_valid=not injector.rejected and reason != "invalid_fault_config",
        )


def run_workflow(spec: dict, inputs: dict, *, catalog: Catalog | None = None,
                 task: dict | None = None, fault_config: FaultConfig | None = None) -> RunResult:
    """Run a TFSM or DAG with a fresh agent, returning an oracle-ready snapshot."""
    return TypedFlowAgent(spec=spec, inputs=inputs, catalog=catalog or load_domains(),
                         task=task, fault_config=fault_config).run()
