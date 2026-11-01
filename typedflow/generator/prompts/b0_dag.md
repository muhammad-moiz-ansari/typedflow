You are given a task and a list of tools. Build a workflow as a directed acyclic graph of tool calls that accomplishes the task: each node is one tool call, and an edge means one call needs the result of another. (B0 baseline: WorfBench-style graph-generation prompt adapted to our typed catalog; NOTE for authors: compare the wording against the official WorfBench prompt before freezing.)

Output format (JSON only): {"spec_version": "tfdag/1", "inputs": {...}, "nodes": [{"id": "n1", "tool": "...", "args": {"param": {"const": ...} | {"ref": "input.x" | "<node_id>.<field>"}}, "deps": ["<node ids it depends on>"]}], "output": {"ref": "<node_id>.<field>"}}.

## Your task
{{TASK}}

Return only JSON.
