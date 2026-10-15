from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .model import Workflow
from .tools import ToolSpec


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    node_id: str | None = None


def _references(value: Any) -> list[str]:
    if isinstance(value, str) and value.startswith("$"):
        return [value[1:].split(".", 1)[0]]
    if isinstance(value, list):
        return [ref for item in value for ref in _references(item)]
    if isinstance(value, dict):
        return [ref for item in value.values() for ref in _references(item)]
    return []


class WorkflowValidator:
    def __init__(self, registry: dict[str, ToolSpec]):
        self.registry = registry

    def validate(self, workflow: Workflow) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        ids = [node.id for node in workflow.nodes]
        id_set = set(ids)
        if len(ids) != len(id_set):
            issues.append(ValidationIssue("duplicate_node", "node identifiers must be unique"))
        if not workflow.nodes:
            issues.append(ValidationIssue("empty_workflow", "workflow must contain at least one node"))
            return issues
        if workflow.output_node not in id_set:
            issues.append(ValidationIssue("missing_output", "output_node does not exist", workflow.output_node))

        for node in workflow.nodes:
            spec = self.registry.get(node.tool)
            if spec is None:
                issues.append(ValidationIssue("unknown_tool", f"unknown tool {node.tool}", node.id))
            else:
                for arg in spec.required_args:
                    if arg not in node.args:
                        issues.append(ValidationIssue("missing_argument", f"missing required argument {arg}", node.id))
            if node.fallback_tool and node.fallback_tool not in self.registry:
                issues.append(ValidationIssue("unknown_fallback", f"unknown fallback tool {node.fallback_tool}", node.id))
            for dep in node.depends_on:
                if dep not in id_set:
                    issues.append(ValidationIssue("missing_dependency", f"dependency {dep} does not exist", node.id))
            for ref in _references(node.args):
                if ref not in id_set:
                    issues.append(ValidationIssue("invalid_reference", f"reference {ref} does not exist", node.id))
                elif ref not in node.depends_on:
                    issues.append(ValidationIssue("undeclared_dependency", f"reference {ref} is not declared in depends_on", node.id))

        issues.extend(self._cycle_issues(workflow))
        issues.extend(self._reachability_issues(workflow))
        return issues

    def _cycle_issues(self, workflow: Workflow) -> list[ValidationIssue]:
        graph = {node.id: set(node.depends_on) for node in workflow.nodes}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node_id: str) -> bool:
            if node_id in visiting:
                return True
            if node_id in visited or node_id not in graph:
                return False
            visiting.add(node_id)
            if any(visit(dep) for dep in graph[node_id]):
                return True
            visiting.remove(node_id)
            visited.add(node_id)
            return False

        return [ValidationIssue("cycle", "workflow contains a dependency cycle")] if any(visit(node) for node in graph) else []

    def _reachability_issues(self, workflow: Workflow) -> list[ValidationIssue]:
        node_map = workflow.node_map()
        reachable: set[str] = set()

        def collect(node_id: str) -> None:
            if node_id in reachable or node_id not in node_map:
                return
            reachable.add(node_id)
            for dep in node_map[node_id].depends_on:
                collect(dep)

        collect(workflow.output_node)
        return [
            ValidationIssue("unreachable_node", "node does not contribute to output", node.id)
            for node in workflow.nodes
            if node.id not in reachable
        ]
