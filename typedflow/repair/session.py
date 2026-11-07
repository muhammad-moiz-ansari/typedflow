"""Run-local recovery state, validation, versioning and installation proposals."""

from copy import deepcopy
from dataclasses import asdict, dataclass

from jsonschema import ValidationError

from typedflow.catalog.registry import Catalog
from typedflow.repair.budget import BudgetLimits, RecoveryBudget
from typedflow.repair.invalidation import plan_resume
from typedflow.repair.patch import apply_patch, diff
from typedflow.repair.safety import WriteSafety
from typedflow.runtime.errors import RuntimeFailure
from typedflow.validator.tfsm import validate


def proposal_feedback(exc: Exception) -> str:
    """Send actionable diagnostics without embedding schemas or rejected payloads."""
    if isinstance(exc, ValidationError):
        path = "/" + "/".join(str(part) for part in exc.absolute_path)
        message = f"Repair schema at {path}: {exc.message}"
    else:
        message = str(exc)
    return message if len(message) <= 1200 else message[:1197] + "..."


class LiveCatalog(Catalog):
    """Read-only live contract view over the original callable registry."""

    def __init__(self, monitor):
        super().__init__(monitor.catalog.registry)
        self.monitor = monitor

    def describe(self, name, revision=1):
        """Resolve each tool independently against this run's persistent drift."""
        return deepcopy(self.monitor.catalog.describe(name, self.monitor.injector.live_revision(name)))


@dataclass
class RecoveryPlan:
    """A validated proposal; the runtime must compile it before committing it."""

    spec: dict
    state: str
    invalidated: set[str]
    decision: str
    report: dict | None
    decision_index: int


class RecoverySession:
    """All mutable recovery state belongs to one agent run."""

    def __init__(self, controller, limits: BudgetLimits, monitor, spec, task, inputs,
                 *, trusted_write_tools=frozenset()):
        self.controller, self.monitor = controller, monitor
        self.budget = RecoveryBudget(limits)
        self.live = LiveCatalog(monitor)
        base_allowed = set(task["allowed_tools"]) if task else set(monitor.catalog.registry)
        self.allowed = set(base_allowed)
        for tool in sorted(base_allowed):
            original = monitor.catalog.get(tool)
            if original is None:
                continue
            for alternate in original.alternates:
                backup = monitor.catalog.get(alternate)
                if backup and original.input_schema == backup.input_schema and original.output_schema == backup.output_schema:
                    self.allowed.add(alternate)
        self.task = {"objective": task.get("objective", "Complete this workflow") if task else "Complete this workflow",
                     "inputs": deepcopy(inputs), "allowed_tools": sorted(self.allowed),
                     "output_schema": deepcopy(task.get("output_schema", {})) if task else {}}
        self.spec = deepcopy(spec)
        self.retry_used: set[tuple] = set()
        self.fallback_used: set[tuple] = set()
        self.decisions: list[dict] = []
        self.versions = [{"version": 0, "spec": deepcopy(spec), "diff_from_prev": [],
                          "created_by": "provided", "validation_report": validate(spec, self.task, catalog=self.live).model_dump()}]
        self.recomputed_transitions = 0
        self.patch_ops = 0
        self.safety = WriteSafety(monitor.catalog, trusted_write_tools)
        monitor.budget, monitor.write_safety = self.budget, self.safety

    def _decision(self, name, reason, **details) -> int:
        self.decisions.append({"decision": name, "reason": reason, "installed": False, **deepcopy(details)})
        return len(self.decisions) - 1

    def _retry(self, failure):
        key = (failure.transition_id, failure.tool)
        if key in self.retry_used:
            raise ValueError("Retry already used for this transition and tool")
        self.retry_used.add(key)
        index = self._decision("retry", "One deterministic retry; no model call")
        return RecoveryPlan(deepcopy(self.spec), failure.state, set(), "retry", None, index)

    def _fallback(self, failure):
        original = self.monitor.catalog.get(failure.tool) if failure.tool else None
        for alternate in original.alternates if original else ():
            key = (failure.transition_id, alternate)
            backup = self.monitor.catalog.get(alternate)
            compatible = backup and backup.input_schema == original.input_schema and backup.output_schema == original.output_schema
            if compatible and alternate in self.allowed and key not in self.fallback_used:
                self.fallback_used.add(key)
                candidate = deepcopy(self.spec)
                transition = next(t for t in candidate["transitions"] if t["id"] == failure.transition_id)
                transition["action"]["tool"] = alternate
                return candidate
        raise RuntimeFailure("no_fallback", "No unused compatible declared alternate is allowed")

    def recover(self, failure, trace, executed_trace) -> RecoveryPlan:
        """Choose fixed recovery or at most two validation-guided model proposals."""
        controller = self.controller
        if failure.failure_class in {"budget_exhausted", "step_limit", "loop_limit", "unsafe_replay",
                                     "unsupported_fault_target", "invalid_limits", "invalid_spec", "invalid_fault_config"}:
            raise RuntimeFailure(failure.failure_class, "Recovery cannot bypass this run-wide safety failure")
        if controller.mode == "none":
            raise RuntimeFailure("abstained", "Recovery disabled by policy")
        self.budget.check_usage()
        self.budget.check_tool(sum(self.monitor.injector.counts.values()))
        key = (failure.transition_id, failure.tool)
        if failure.failure_class in {"tool_timeout", "output_schema_violation"} and key not in self.retry_used:
            return self._retry(failure)
        fallback = failure.failure_class in {"tool_unavailable", "tool_error", "tool_timeout", "output_schema_violation"}
        feedback = None
        for attempt in range(2):
            index = None
            try:
                if fallback:
                    name, candidate = "fallback", self._fallback(failure)
                    index = self._decision(name, "Compatible declared alternate; no model call")
                    fallback = False
                else:
                    if controller.mode != "model" or controller.llm is None:
                        raise RuntimeFailure("abstained", "No model repair policy is available")
                    context = controller.context(self.spec, failure, trace, self.budget,
                                                 sum(self.monitor.injector.counts.values()), self.live, feedback)
                    proposal = controller.propose(context, self.budget, self.monitor.injector.config.rep)
                    name = proposal["decision"]
                    index = self._decision(name, proposal["reason"], proposal=proposal)
                    if name == "abstain":
                        raise RuntimeFailure("abstained", proposal["reason"])
                    if name == "retry":
                        return self._retry(failure)
                    if name == "fallback":
                        candidate = self._fallback(failure)
                    elif name == "patch":
                        candidate = apply_patch(self.spec, proposal["patch"])
                    elif name == "replan":
                        self.safety.check_plan(self.spec, self.spec, replan=True)
                        candidate = controller.replan(self.task, self.live, failure, self.budget,
                                                      self.monitor.injector.config.rep)
                report = validate(candidate, self.task, catalog=self.live)
                validation = report.model_dump()
                if index is not None:
                    self.decisions[index].update(candidate=deepcopy(candidate), validation_report=validation)
                if not report.valid:
                    raise ValueError("\n".join(issue.render() for issue in report.errors[:15]))
                if candidate["inputs"] != self.spec["inputs"]:
                    raise ValueError("Recovery must retain the task input contract")
                self.safety.check_plan(self.spec, candidate, replan=name == "replan")
                if not diff(self.spec, candidate) and name != "replan":
                    raise ValueError("Repair did not change the active spec")
                resume = plan_resume(self.spec, candidate, executed_trace, failure.state)
                self.safety.check_resume(self.spec, resume.invalidated, resume.changed)
                state = candidate["initial"] if name == "replan" else resume.state
                if state not in {s["name"] for s in candidate["states"]}:
                    raise ValueError("Repair removed the required resume state")
                invalidated = ({t["action"]["output_key"] for t in self.spec["transitions"] if "action" in t}
                               if name == "replan" else resume.invalidated)
                return RecoveryPlan(candidate, state, invalidated, name, validation, index)
            except RuntimeFailure:
                raise
            except Exception as exc:
                feedback = [proposal_feedback(exc)]
                if index is None:
                    index = self._decision("invalid_proposal", str(exc))
                self.decisions[index]["error"] = str(exc)
                # Fixed fallback gets no model-guided second proposal.
                if controller.mode != "model" or attempt == 1:
                    raise RuntimeFailure("repair_rejected", "No validated recovery candidate") from exc
        raise RuntimeFailure("repair_rejected", "No validated recovery candidate")

    def approve(self, plan: RecoveryPlan):
        """Ask only about compiled, safe changes; approval cannot mutate the plan."""
        callback = self.controller.approval_callback
        if callback is None or plan.decision == "retry":
            return
        decision = self.decisions[plan.decision_index]
        payload = {"decision": plan.decision, "reason": decision["reason"],
                   "proposal": deepcopy(decision.get("proposal")),
                   "original_spec": deepcopy(self.spec), "candidate": deepcopy(plan.spec),
                   "diff": diff(self.spec, plan.spec), "validation_report": deepcopy(plan.report),
                   "resume_state": plan.state, "invalidated": sorted(plan.invalidated)}
        decision["approval"] = "pending"
        try:
            approved = callback(payload) is True
        except (Exception, KeyboardInterrupt) as exc:
            decision.update(approval="error", approval_error=str(exc))
            raise RuntimeFailure("approval_error", "Approval unavailable; candidate was not installed") from exc
        decision["approval"] = "approved" if approved else "rejected"
        if not approved:
            raise RuntimeFailure("approval_rejected", "User rejected recovery; candidate was not installed")

    def accept(self, plan: RecoveryPlan):
        """Commit only after native compilation and replay checks have succeeded."""
        self.decisions[plan.decision_index]["installed"] = True
        if plan.decision == "retry":
            return
        self.versions.append({"version": len(self.versions), "spec": deepcopy(plan.spec),
                              "diff_from_prev": diff(self.spec, plan.spec), "validation_report": plan.report,
                              "created_by": plan.decision})
        proposal = self.decisions[plan.decision_index].get("proposal", {})
        self.patch_ops += len(proposal.get("patch", []))
        self.spec = deepcopy(plan.spec)

    def cost(self, tool_calls: int) -> dict:
        """Expose numeric totals and the raw purpose-specific usage records."""
        calls = self.budget.calls
        return {"llm_calls_by_purpose": {purpose: sum(c["purpose"] == purpose for c in calls)
                                         for purpose in ("repair", "replan")},
                "in_tokens": self.budget.in_tokens, "out_tokens": self.budget.out_tokens,
                "recovery_tokens": self.budget.in_tokens + self.budget.out_tokens,
                "usage_known": self.budget.usage_known, "usd": 0.0, "tool_calls": tool_calls,
                "repair_calls": self.budget.repair_calls, "patch_ops": self.patch_ops,
                "recomputed_transitions": self.recomputed_transitions,
                "limits": asdict(self.budget.limits),
                "recovery_preflights": deepcopy(self.budget.preflights)}
