"""Tiny reference interpreter for TFSM specs (tests only; the real runtime is Moiz's)."""
from __future__ import annotations

from typing import Any

from typedflow.catalog import store


def get_path(belief: dict, ref: str) -> Any:
    cur: Any = belief
    for seg in ref.split("."):
        cur = cur[int(seg)] if isinstance(cur, list) else cur[seg]
    return cur


def _val(v: dict, b: dict):
    return v["const"] if "const" in v else get_path(b, v["ref"])


def eval_guard(g: dict | None, b: dict) -> bool:
    if g is None:
        return True
    if "all" in g:
        return all(eval_guard(x, b) for x in g["all"])
    if "any" in g:
        return any(eval_guard(x, b) for x in g["any"])
    if "not" in g:
        return not eval_guard(g["not"], b)
    op = g["op"]
    try:
        a = get_path(b, g["ref"])
    except (KeyError, IndexError, ValueError):
        return op == "not_exists"
    if op == "exists":
        return True
    if op == "not_exists":
        return False
    v = _val(g["value"], b)
    if op.startswith("len"):
        a, op = len(a), op[3:]
    return {"==": a == v, "!=": a != v, "<": a < v, "<=": a <= v, ">": a > v, ">=": a >= v}[op]


def run(spec: dict, inputs: dict, catalog) -> tuple[str, Any]:
    """Execute; returns (terminal_kind, output)."""
    store.reset()
    b: dict = {"input": dict(inputs)}
    state = spec["initial"]
    term = {s["name"]: s.get("terminal") for s in spec["states"]}
    for _ in range(spec.get("limits", {}).get("max_steps", 30)):
        if term[state]:
            return term[state], (get_path(b, spec["output"]["ref"]) if term[state] == "success" else None)
        for t in spec["transitions"]:
            if t["source"] == state and eval_guard(t.get("guard"), b):
                a = t.get("action")
                if a:
                    b[a["output_key"]] = catalog.call(a["tool"], **{k: _val(v, b) for k, v in a["args"].items()})
                state = t["dest"]
                break
        else:
            raise RuntimeError(f"no_enabled_transition in {state}")
    raise RuntimeError("step_limit")


def compare(expected: dict, actual: dict, modes: dict) -> bool:
    for k, mode in modes.items():
        e, a = expected[k], actual.get(k)
        if mode == "exact" and e != a:
            return False
        if mode.startswith("abs_tol:") and abs(e - a) > float(mode.split(":")[1]):
            return False
        if mode == "ordered" and e != a:
            return False
        if mode == "set" and sorted(map(str, e)) != sorted(map(str, a)):
            return False
        if mode == "subset_keys" and any(a.get(x) != y for x, y in e.items()):
            return False
    return True
