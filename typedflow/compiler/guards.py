"""Evaluate the TFSM guard language as data, without eval or coercion."""

import operator

from typedflow.compiler.refs import bind, resolve
from typedflow.runtime.errors import RuntimeFailure

OPS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le,
       ">": operator.gt, ">=": operator.ge}


def evaluate_guard(guard: dict | None, data: dict) -> bool:
    """Evaluate one guard with short circuiting and explicit reference failures."""
    if guard is None:
        return True
    if "all" in guard:
        return all(evaluate_guard(g, data) for g in guard["all"])
    if "any" in guard:
        return any(evaluate_guard(g, data) for g in guard["any"])
    if "not" in guard:
        return not evaluate_guard(guard["not"], data)
    op = guard["op"]
    try:
        left = resolve(data, guard["ref"])
    except RuntimeFailure:
        if op in ("exists", "not_exists"):
            return op == "not_exists"
        raise
    if op in ("exists", "not_exists"):
        return op == "exists"
    right = bind(guard["value"], data)
    if op.startswith("len"):
        if not isinstance(left, (str, list)) or type(right) is not int:
            raise RuntimeFailure("guard_error", "Length guards require a string/array and an integer")
        left, op = len(left), op[3:]
    elif op in ("<", "<=", ">", ">="):
        if type(left) not in (int, float) or type(right) not in (int, float):
            raise RuntimeFailure("guard_error", "Ordering guards require numeric operands")
    elif type(left) is not type(right) and not (type(left) in (int, float) and type(right) in (int, float)):
        raise RuntimeFailure("guard_error", "Equality guards require compatible operand types")
    return OPS[op](left, right)
