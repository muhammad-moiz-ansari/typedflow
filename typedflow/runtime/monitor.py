"""Tool-call monitoring and structured failures for later controller handoff."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from typing import Any

from jsonschema import Draft202012Validator, ValidationError

from typedflow.catalog import store
from typedflow.catalog.errors import ToolTimeout, ToolUnavailable
from typedflow.catalog.registry import Catalog
from typedflow.runtime.errors import RuntimeFailure
from typedflow.runtime.faults import FaultConfig, FaultInjector


@dataclass(frozen=True)
class FailureRecord:
    """Failure context, with invalid observed output kept outside the belief."""

    failure_class: str
    transition_id: str | None
    state: str
    tool: str | None
    args: dict
    error: str
    declared_schema: dict | None = None
    live_schema: dict | None = None
    observed_output: Any = None
    output_observed: bool = False
    side_effect: bool = False
    store_before: dict | None = None
    store_after: dict | None = None

    @property
    def store_changed(self) -> bool:
        """Report an observed write without assuming that the tool was rolled back."""
        return self.store_before is not None and self.store_before != self.store_after

    def to_dict(self) -> dict:
        """Serialize using the evaluation/controller 'class' field."""
        value = asdict(self)
        value["class"] = value.pop("failure_class")
        value["store_changed"] = self.store_changed
        return value


class ExecutionMonitor:
    """One run's tool calls, injector, live contracts and failure records."""

    def __init__(self, catalog: Catalog, config: FaultConfig | None = None):
        self.catalog = catalog
        self.injector = FaultInjector(catalog, config)
        self.failures: list[FailureRecord] = []
        self.calls: list[dict] = []
        self.budget = None
        self.write_safety = None

    def live_schema(self, tool: str | None) -> dict | None:
        """Snapshot this run's live output contract."""
        if tool is None or tool not in self.catalog:
            return None
        return deepcopy(self.catalog.describe(tool, self.injector.live_revision(tool))["output_schema"])

    def record_failure(self, exc: Exception, *, transition_id: str | None, state: str,
                       tool: str | None = None, args: dict | None = None,
                       declared_schema: dict | None = None, observed_output: Any = None,
                       output_observed: bool = False, store_before: dict | None = None) -> FailureRecord:
        """Record an exception once, including non-tool failures from the agent."""
        if isinstance(exc, RuntimeFailure) and exc.failure_record is not None:
            return exc.failure_record
        kind = (exc.kind if isinstance(exc, RuntimeFailure) else
                "invalid_spec" if isinstance(exc, (ValueError, KeyError, ValidationError)) else "runtime_error")
        contract = self.catalog.describe(tool) if tool is not None and tool in self.catalog else None
        if declared_schema is None and contract is not None:
            declared_schema = contract["output_schema"]
        record = FailureRecord(
            kind, transition_id, state, tool, deepcopy(args or {}), str(exc),
            deepcopy(declared_schema), self.live_schema(tool), deepcopy(observed_output), output_observed,
            bool(contract and contract["side_effect"]), deepcopy(store_before),
            deepcopy(store.STORE) if store_before is not None else None,
        )
        self.failures.append(record)
        if isinstance(exc, RuntimeFailure):
            exc.transition_id, exc.failure_record = transition_id, record
        return record

    def invoke(self, tool: str, args: dict, *, transition_id: str, state: str,
               allowed_tools: set[str], declared_contract: dict | None) -> Any:
        """Validate, inject, call and classify before BaseAction can publish output."""
        output, observed, before = None, False, None
        call = None
        try:
            if tool not in allowed_tools or tool not in self.catalog:
                raise RuntimeFailure("tool_unavailable", f"Tool not allowed or registered: {tool}")
            contract = declared_contract or deepcopy(self.catalog.describe(tool))
            try:
                Draft202012Validator(contract["input_schema"]).validate(args)
            except ValidationError as exc:
                raise RuntimeFailure("input_schema_violation", exc.message) from exc
            if self.budget is not None:
                self.budget.check_tool(sum(self.injector.counts.values()))
            if contract["side_effect"] and self.write_safety is not None:
                self.write_safety.check_call(transition_id, tool, args)
            if contract["side_effect"]:
                before = deepcopy(store.STORE)
            first_event = len(self.injector.events)
            call = {"tool": tool, "k": self.injector.counts[tool] + 1, "state": state,
                    "transition_id": transition_id, "args": deepcopy(args)}
            try:
                output = self.injector.call(tool, deepcopy(args))
            except ToolTimeout as exc:
                raise RuntimeFailure("tool_timeout", str(exc)) from exc
            except ToolUnavailable as exc:
                raise RuntimeFailure("tool_unavailable", str(exc)) from exc
            except RuntimeFailure:
                raise
            except Exception as exc:
                raise RuntimeFailure("tool_error", str(exc)) from exc
            observed = True
            declared = Draft202012Validator(contract["output_schema"])
            if not declared.is_valid(output):
                live = Draft202012Validator(self.live_schema(tool))
                kind = "schema_drift" if live.is_valid(output) else "output_schema_violation"
                detail = next(declared.iter_errors(output)).message
                raise RuntimeFailure(kind, detail)
            return deepcopy(output)
        except RuntimeFailure as exc:
            self.record_failure(exc, transition_id=transition_id, state=state, tool=tool, args=args,
                                declared_schema=declared_contract["output_schema"] if declared_contract else None,
                                observed_output=output, output_observed=observed, store_before=before)
            if call is not None:
                call.update(error=str(exc), failure_class=exc.kind)
            raise
        finally:
            if call is not None:
                events = [event.to_dict() for event in self.injector.events[first_event:]]
                call.update(fault_injected=bool(events), faults=events, output_observed=observed)
                if observed:
                    call["observed_output"] = deepcopy(output)
                if before is not None:
                    call.update(store_before=before, store_after=deepcopy(store.STORE))
                    blocked = any(event["class"] in ("timeout", "unavailable", "persistent_error") for event in events)
                    if self.write_safety is not None and not blocked and call.get("failure_class") != "unsupported_fault_target":
                        self.write_safety.remember(transition_id, tool, args)
                self.calls.append(call)
