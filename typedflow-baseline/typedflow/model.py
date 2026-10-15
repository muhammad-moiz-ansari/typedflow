from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Node:
    id: str
    tool: str
    args: dict[str, Any] = field(default_factory=dict)
    depends_on: tuple[str, ...] = ()
    fallback_tool: str | None = None
    max_retries: int = 0

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Node":
        return cls(
            id=str(raw["id"]),
            tool=str(raw["tool"]),
            args=dict(raw.get("args", {})),
            depends_on=tuple(str(item) for item in raw.get("depends_on", [])),
            fallback_tool=raw.get("fallback_tool"),
            max_retries=int(raw.get("max_retries", 0)),
        )


@dataclass(frozen=True)
class Workflow:
    id: str
    objective: str
    nodes: tuple[Node, ...]
    output_node: str

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Workflow":
        nodes = tuple(Node.from_dict(node) for node in raw.get("nodes", []))
        return cls(
            id=str(raw["id"]),
            objective=str(raw.get("objective", "")),
            nodes=nodes,
            output_node=str(raw.get("output_node", nodes[-1].id if nodes else "")),
        )

    def node_map(self) -> dict[str, Node]:
        return {node.id: node for node in self.nodes}
