"""Definite-assignment analysis (V046): must-analysis iterated to a fixpoint."""
from __future__ import annotations

from typing import Any


def definite_assignment(spec: dict[str, Any]) -> dict[str, set[str]]:
    """IN[state]: keys assigned on EVERY path from ``initial`` to the state.

    Keys are ``input.<name>`` for inputs and ``output_key`` for tool results.
    """
    inputs = {f"input.{n}" for n in spec["inputs"]}
    keys = set(inputs)
    for t in spec["transitions"]:
        if t.get("action"):
            keys.add(t["action"]["output_key"])
    states = [s["name"] for s in spec["states"]]
    IN = {s: set(keys) for s in states}
    IN[spec["initial"]] = set(inputs)
    changed = True
    while changed:
        changed = False
        for s in states:
            if s == spec["initial"]:
                continue
            outs = []
            for t in spec["transitions"]:
                if t["dest"] == s and t["source"] in IN:
                    o = set(IN[t["source"]])
                    if t.get("action"):
                        o.add(t["action"]["output_key"])
                    outs.append(o)
            new = set.intersection(*outs) if outs else set(keys)
            if new != IN[s]:
                IN[s] = new
                changed = True
    return IN
