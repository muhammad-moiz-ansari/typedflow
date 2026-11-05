"""S1 structural checks on the official textual Node/Edges representation.

This is a validator, not an implementation of WorfEval semantic matching.
"""
from __future__ import annotations

import ast
import re
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class WorfIssue:
    code: str
    message: str


def tool_names(task: dict) -> list[str]:
    """Extract the literal API list in frozen ToolAlpaca/ToolBench input only."""
    if task["family"] != "function_calling":
        return []
    text = task["input_messages"][-1]["content"]
    marker = next((m for m in ("The api list you can use:", "api_list:") if m in text), None)
    if marker is None:
        raise ValueError(f"{task['id']}: unrecognised API list format")
    tools = ast.literal_eval(text.split(marker, 1)[1].strip())
    if not isinstance(tools, list) or not tools:
        raise ValueError("empty API list")
    names = [t["name"] for t in tools]
    if any(not isinstance(name, str) or not name for name in names):
        raise ValueError("invalid API name")
    return names


def validate(text: str, *, allowed_tools: list[str] | None = None) -> list[WorfIssue]:
    """Check parse, range, acyclicity and START-to-END coverage, then tool names.

    Numeric ids must be contiguous from 1, matching upstream's positional parser.
    Both colon/dot node numbering and Edge/Edges headings occur upstream.
    """
    issues = []
    node_section = re.search(r"\bNodes?\s*:\s*(.*?)\bEdges?\s*:", text, re.S | re.I)
    if not node_section:
        return [WorfIssue("W001", "Use Node: and Edges: headings.")]
    pairs = re.findall(r"^\s*(\d+)\s*[:.]\s*(.+?)\s*$", node_section[1], re.M)
    if not pairs:
        return [WorfIssue("W002", "Node list must be nonempty.")]
    ids = [identifier for identifier, _ in pairs]
    if ids != [str(i) for i in range(1, len(pairs) + 1)]:
        return [WorfIssue("W001", "Number nodes consecutively from 1, without duplicates.")]
    edge_text = text[node_section.end():]
    edges = re.findall(r"\(\s*(START|END|\d+)\s*,\s*(START|END|\d+)\s*\)", edge_text)
    residue = re.sub(r"\(\s*(START|END|\d+)\s*,\s*(START|END|\d+)\s*\)", "", edge_text)
    if not edges or residue.strip(" \t\r\n,;`"):
        return [WorfIssue("W001", "Edges must be pairs such as (START,1) and (1,END).")]
    vertices = {"START", "END", *ids}
    if any(a not in vertices or b not in vertices for a, b in edges):
        return [WorfIssue("W003", "An edge endpoint is not a declared node.")]
    adjacency = {node: set() for node in vertices}
    reverse = {node: set() for node in vertices}
    for a, b in edges:
        adjacency[a].add(b)
        reverse[b].add(a)
    indegree = {node: len(reverse[node]) for node in vertices}
    ready = deque(node for node, degree in indegree.items() if degree == 0)
    visited = 0
    while ready:
        node = ready.popleft()
        visited += 1
        for target in adjacency[node]:
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if visited != len(vertices):
        issues.append(WorfIssue("W004", "Workflow must be acyclic."))

    def reachable(start, graph):
        seen, todo = set(), [start]
        while todo:
            node = todo.pop()
            if node not in seen:
                seen.add(node)
                todo.extend(graph[node] - seen)
        return seen

    if (reachable("START", adjacency) != vertices or reachable("END", reverse) != vertices
            or reverse["START"] or adjacency["END"]):
        issues.append(WorfIssue("W005", "Every node must lie on a START-to-END path."))
    if allowed_tools is not None:
        if not allowed_tools:
            raise ValueError("function-calling validation requires a nonempty tool list")
        for identifier, description in pairs:
            if not any(re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", description)
                       for name in allowed_tools):
                issues.append(WorfIssue("W006", f"Node {identifier} must name an allowed tool."))
    return issues
