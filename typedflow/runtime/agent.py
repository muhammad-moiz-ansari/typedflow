"""Bounded, synchronous workflow execution inside the real Sherpa engine."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from threading import RLock
from time import perf_counter
from typing import Any
import json

from jsonschema import Draft202012Validator, ValidationError
from pydantic import Field, PrivateAttr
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
from typedflow.repair.budget import BudgetLimits
from typedflow.repair.session import RecoverySession

# The catalog store is process-global. Serialize these runs and snapshot it;
# belief, visit counters and state machines themselves remain per-run objects.
_RUN_LOCK = RLock()


class EventTrace(list):
    """Keep model-visible events deterministic; optionally observe timed copies."""

    def __init__(self, listener=None):
        super().__init__()
        self.listener = listener

    def append(self, event):
        super().append(event)
        if self.listener is not None:
            self.listener(deepcopy(event))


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
    spec_versions: list[dict] = field(default_factory=list)
    recovery_decisions: list[dict] = field(default_factory=list)
    recovery_calls: list[dict] = field(default_factory=list)
    cost: dict = field(default_factory=dict)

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
    Each run starts fresh. Optional recovery retains run-wide safety accounting.
    """

    name: str = "typedflow"
    description: str = "Deterministic typed workflow execution"
    spec: dict
    inputs: dict = Field(default_factory=dict)
    catalog: Any = Field(default_factory=load_domains)
    task: dict | None = None
    fault_config: FaultConfig | None = None
    monitor: Any = Field(default=None, exclude=True)
    recovery_controller: Any = Field(default=None, exclude=True)
    budget_limits: BudgetLimits = Field(default_factory=BudgetLimits)
    trusted_write_tools: frozenset[str] = frozenset()
    recovery_session: Any = Field(default=None, exclude=True)
    trace_callback: Any = Field(default=None, exclude=True)
    _run_started: float = PrivateAttr(default=0.0)

    def create_actions(self) -> list:
        """Actions are installed on native transitions by the compiler."""
        return []

    def synthesize_output(self) -> Any:
        """Resolve the spec output without an LLM call."""
        active = self.recovery_session.spec if self.recovery_session else executable_spec(self.spec)
        return deepcopy(resolve(self.belief.get_dict(), active["output"]["ref"]))

    async def async_run(self) -> RunResult:
        """Use the same bounded execution path; tools in this phase are synchronous."""
        return self.run()

    def run(self) -> RunResult:
        """Reset run state and return outcome, trace, belief and final store copies."""
        with _RUN_LOCK:
            self._run_started = perf_counter()
            return self._run_locked()

    def _run_locked(self) -> RunResult:
        store.reset()
        self.belief = Belief()
        self.policy = None
        self.recovery_session = None
        trace: list[dict] = EventTrace(self.trace_callback)
        transitions: dict[str, dict] = {}
        call_args: dict = {}
        call_start = 0
        output, output_observed = None, False
        state, current, steps = "", None, 0
        attempts = 0
        executed_ids, executed_calls = set(), set()
        recomputing = False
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
            if self.recovery_controller is not None:
                self.recovery_session = RecoverySession(self.recovery_controller, self.budget_limits,
                                                        self.monitor, spec, self.task, self.inputs,
                                                        trusted_write_tools=self.trusted_write_tools)
                allowed = self.recovery_session.allowed
            session = self.recovery_session
            machine = compile_tfsm(spec, self.belief, session.live if session else self.catalog, allowed, self.monitor)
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
                try:
                    state, current = machine.state, None
                    call_args = {}
                    output, output_observed = None, False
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
                    if (attempts if session else steps) >= max_steps:
                        raise RuntimeFailure("step_limit", f"Reached {max_steps} transition attempts")
                    selected = self.policy.select_action(self.belief)
                    if selected is None:
                        raise RuntimeFailure("no_enabled_transition", f"No enabled transition in {state}")
                    current = transitions[selected.action.transition_id]
                    if visits[current["dest"]] >= max_visits:
                        raise RuntimeFailure("loop_limit", f"Entering {current['dest']} would exceed {max_visits} visits")
                    attempts += 1
                    action = current.get("action")
                    call_args = {k: bind(v, self.belief.get_dict()) for k, v in action["args"].items()} if action else {}
                    if not selected.action(**selected.args):
                        raise RuntimeFailure("no_enabled_transition", f"Sherpa refused transition {current['id']}")
                    steps += 1
                    visits[machine.state] += 1
                    event = {"step": attempts if session else steps, "state": state,
                             "transition_id": current["id"], "dest": machine.state}
                    signature = json.dumps([action["tool"], call_args], sort_keys=True) if action else None
                    if session and recomputing and (current["id"] in executed_ids or signature in executed_calls):
                        session.recomputed_transitions += 1
                    executed_ids.add(current["id"])
                    if signature:
                        executed_calls.add(signature)
                    if action:
                        event.update(tool=action["tool"], args=call_args,
                                     output=deepcopy(self.belief.get(action["output_key"])))
                    if session:
                        event["spec_version"] = len(session.versions) - 1
                    self._attach_fault_trace(event, call_start)
                    trace.append(event)
                except Exception as exc:
                    if not session:
                        raise
                    if current is None and isinstance(exc, RuntimeFailure):
                        current = transitions.get(exc.transition_id)
                    record = self.monitor.record_failure(
                        exc, transition_id=current["id"] if current else None, state=state,
                        tool=current.get("action", {}).get("tool") if current else None,
                        args=call_args, observed_output=output, output_observed=output_observed)
                    event = {"step": attempts, "state": state, "transition_id": record.transition_id,
                             "tool": record.tool, "args": record.args, "failure_class": record.failure_class,
                             "error": record.error, "failure_record": record.to_dict(),
                             "spec_version": len(session.versions) - 1}
                    self._attach_fault_trace(event, call_start)
                    trace.append(event)
                    if session.controller.mode == "none":
                        terminal = "abstained" if record.failure_class == "budget_exhausted" else "failed"
                        return self._result(terminal, None, state, record.failure_class, True, trace)
                    try:
                        if attempts >= max_steps:
                            raise RuntimeFailure("step_limit", "No transition attempts remain for recovery")
                        plan = session.recover(record, trace, trace)
                        if plan.decision != "retry":
                            new_belief = Belief()
                            new_data = ({"input": deepcopy(self.inputs)} if plan.decision == "replan"
                                        else {k: deepcopy(v) for k, v in self.belief.get_dict().items()
                                              if k not in plan.invalidated})
                            new_belief.belief_data = new_data
                            new_machine = compile_tfsm(plan.spec, new_belief, session.live, allowed, self.monitor)
                            new_machine.sm.set_state(plan.state)
                            new_limits = plan.spec.get("limits", {})
                            next_steps = min(max_steps, new_limits.get("max_steps", 30))
                            next_visits = min(max_visits, new_limits.get("max_visits_per_state", 3))
                            if visits[plan.state] >= next_visits or attempts >= next_steps:
                                raise RuntimeFailure("loop_limit" if visits[plan.state] >= next_visits else "step_limit",
                                                     "Recovery cannot reset run-wide transition limits")
                            session.approve(plan)
                            self.belief, machine = new_belief, new_machine
                            spec = deepcopy(plan.spec)
                            max_steps, max_visits = next_steps, next_visits
                            visits[plan.state] += 1
                            transitions = {t["id"]: t for t in spec["transitions"]}
                            terminals = {s["name"]: s.get("terminal") for s in spec["states"]}
                            self.policy = GuardedPolicy(transitions=deepcopy(spec["transitions"]))
                            recomputing = True
                        session.accept(plan)
                        trace.append({"step": attempts, "state": machine.state, "decision": plan.decision,
                                      "invalidated": sorted(plan.invalidated), "spec_version": len(session.versions) - 1})
                    except Exception as stop:
                        reason = stop.kind if isinstance(stop, RuntimeFailure) else "repair_rejected"
                        if reason in ("budget_exhausted", "loop_limit", "step_limit", "unsafe_replay"):
                            self.monitor.record_failure(stop, transition_id=record.transition_id, state=state,
                                                        tool=record.tool, args=record.args)
                        fixed_failure = session.controller.mode == "fixed" and reason in {"no_fallback", "repair_rejected", "abstained"}
                        terminal, decision = ("failed", "fail") if fixed_failure else ("abstained", "abstain")
                        session.decisions.append({"decision": decision, "reason": reason, "error": str(stop), "installed": False})
                        trace.append({"step": attempts, "state": state, "decision": decision, "end_reason": reason})
                        return self._result(terminal, None, state, reason, True, trace)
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
        session = self.recovery_session
        cost = session.cost(sum(injector.counts.values())) if session else {}
        if session:
            cost["wall_ms"] = (perf_counter() - self._run_started) * 1000
            cost["llm_calls"] = session.budget.repair_calls
        return RunResult(
            terminal, output, state, reason, failed, list(trace),
            deepcopy(self.belief.get_dict()), deepcopy(store.STORE),
            failures=deepcopy(self.monitor.failures),
            faults_realised=[event.to_dict() for event in injector.events],
            faults_rejected=deepcopy(injector.rejected), recoverable=injector.recoverable,
            tool_calls=sum(injector.counts.values()), tool_call_records=deepcopy(self.monitor.calls),
            fault_config=injector.config.to_dict(),
            experiment_valid=not injector.rejected and reason != "invalid_fault_config",
            spec_versions=deepcopy(session.versions) if session else [],
            recovery_decisions=deepcopy(session.decisions) if session else [],
            recovery_calls=deepcopy(session.budget.calls) if session else [],
            cost=cost,
        )


def run_workflow(spec: dict, inputs: dict, *, catalog: Catalog | None = None,
                 task: dict | None = None, fault_config: FaultConfig | None = None,
                 recovery_controller=None, budget_limits: BudgetLimits | None = None,
                 trusted_write_tools: frozenset[str] = frozenset(), trace_callback=None) -> RunResult:
    """Run a TFSM or DAG with a fresh agent, returning an oracle-ready snapshot."""
    return TypedFlowAgent(spec=spec, inputs=inputs, catalog=catalog or load_domains(),
                         task=task, fault_config=fault_config, recovery_controller=recovery_controller,
                         budget_limits=budget_limits or BudgetLimits(), trusted_write_tools=trusted_write_tools,
                         trace_callback=trace_callback).run()
