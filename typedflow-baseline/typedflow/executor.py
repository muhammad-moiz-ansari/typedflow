from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from .model import Node, Workflow
from .tools import ToolExecutionError, ToolSpec
from .validator import WorkflowValidator


@dataclass
class TraceEvent:
    node_id: str
    tool: str
    status: str
    duration_ms: float
    detail: str = ""


@dataclass
class ExecutionResult:
    workflow_id: str
    success: bool
    output: Any = None
    validation_issues: list[dict[str, Any]] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)
    recovered_failures: int = 0
    total_ms: float = 0.0

    @property
    def tool_calls(self) -> int:
        return len([event for event in self.trace if event.status in {"ok", "failed", "recovered"}])


class WorkflowExecutor:
    def __init__(self, registry: dict[str, ToolSpec], enable_repair: bool = False):
        self.registry = registry
        self.enable_repair = enable_repair
        self.validator = WorkflowValidator(registry)

    def execute(self, workflow: Workflow) -> ExecutionResult:
        started = perf_counter()
        issues = self.validator.validate(workflow)
        if issues:
            return ExecutionResult(
                workflow_id=workflow.id,
                success=False,
                validation_issues=[issue.__dict__ for issue in issues],
                total_ms=(perf_counter() - started) * 1000,
            )

        outputs: dict[str, Any] = {}
        trace: list[TraceEvent] = []
        pending = {node.id: node for node in workflow.nodes}
        recovered = 0

        while pending:
            ready = [node for node in pending.values() if all(dep in outputs for dep in node.depends_on)]
            if not ready:
                break
            for node in ready:
                try:
                    outputs[node.id] = self._run_node(node, outputs, trace)
                except ToolExecutionError as exc:
                    if self.enable_repair and node.fallback_tool:
                        outputs[node.id] = self._run_fallback(node, outputs, trace, str(exc))
                        recovered += 1
                    else:
                        return ExecutionResult(
                            workflow_id=workflow.id,
                            success=False,
                            output={"error": str(exc), "node": node.id},
                            trace=trace,
                            total_ms=(perf_counter() - started) * 1000,
                        )
                del pending[node.id]

        return ExecutionResult(
            workflow_id=workflow.id,
            success=workflow.output_node in outputs,
            output=outputs.get(workflow.output_node),
            trace=trace,
            recovered_failures=recovered,
            total_ms=(perf_counter() - started) * 1000,
        )

    def _resolve(self, value: Any, outputs: dict[str, Any]) -> Any:
        if isinstance(value, str) and value.startswith("$"):
            path = value[1:].split(".")
            resolved: Any = outputs[path[0]]
            for part in path[1:]:
                resolved = resolved[part]
            return resolved
        if isinstance(value, list):
            return [self._resolve(item, outputs) for item in value]
        if isinstance(value, dict):
            return {key: self._resolve(item, outputs) for key, item in value.items()}
        return value

    def _run_node(self, node: Node, outputs: dict[str, Any], trace: list[TraceEvent]) -> Any:
        spec = self.registry[node.tool]
        args = self._resolve(node.args, outputs)
        attempts = node.max_retries + 1
        last_error = ""
        for _ in range(attempts):
            started = perf_counter()
            try:
                result = spec.function(**args)
                trace.append(TraceEvent(node.id, node.tool, "ok", (perf_counter() - started) * 1000))
                return result
            except Exception as exc:
                last_error = str(exc)
                trace.append(TraceEvent(node.id, node.tool, "failed", (perf_counter() - started) * 1000, last_error))
        raise ToolExecutionError(last_error)

    def _run_fallback(self, node: Node, outputs: dict[str, Any], trace: list[TraceEvent], reason: str) -> Any:
        assert node.fallback_tool is not None
        spec = self.registry[node.fallback_tool]
        args = self._resolve(node.args, outputs)
        started = perf_counter()
        result = spec.function(**args)
        trace.append(TraceEvent(node.id, node.fallback_tool, "recovered", (perf_counter() - started) * 1000, reason))
        return result
