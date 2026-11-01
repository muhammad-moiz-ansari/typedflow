"""JSON-Schema path walking and compatibility rules (V047 / V048)."""
from __future__ import annotations

from typing import Any

PRIMS = {"string", "number", "integer", "boolean", "array", "object", "null"}


def json_type(v: Any) -> str:
    """JSON type name of a Python value."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return "object"


def _t(s: dict) -> str | None:
    t = s.get("type")
    return t if isinstance(t, str) else None


def resolve_path(schema: dict | None, segments: list[str]) -> tuple[dict | None, str]:
    """Walk ``segments`` through ``schema``. Returns (schema, error); error is '' on success."""
    cur = schema
    for seg in segments:
        if cur is None:
            return None, "no schema to walk"
        if seg.lstrip("-").isdigit():
            if _t(cur) != "array":
                return None, f"integer index '{seg}' used on a non-array value"
            cur = cur.get("items")
            if cur is None:
                return None, f"array has no declared item schema for index '{seg}'"
        else:
            if _t(cur) != "object":
                return None, f"field '{seg}' accessed on a non-object value"
            props = cur.get("properties", {})
            if seg not in props:
                return None, f"field '{seg}' is not in the declared output schema"
            cur = props[seg]
    return cur, ""


def compatible(prod: dict | None, param: dict) -> tuple[bool, str]:
    """Can a value of schema ``prod`` be passed where ``param`` is expected?"""
    if prod is None:
        return False, "producer schema is missing"
    if not param or ("type" not in param and "enum" not in param):
        return True, ""  # parameter accepts any value
    pt, qt = _t(prod), _t(param)
    if qt is None:
        return True, ""
    if "enum" in param and "enum" in prod:
        if not set(prod["enum"]) <= set(param["enum"]):
            return False, "producer enum values are not all accepted"
    if pt is None:
        return False, f"producer has no declared type but '{qt}' is required"
    if pt != qt and not (pt == "integer" and qt == "number"):
        return False, f"type mismatch: got {pt}, expected {qt}"
    if qt == "array" and "items" in param:
        if "items" not in prod:
            return False, "array item type is not guaranteed"
        ok, why = compatible(prod["items"], param["items"])
        if not ok:
            return False, "array items: " + why
    if qt == "object":
        guaranteed = set(prod.get("required", []))
        missing = [r for r in param.get("required", []) if r not in guaranteed]
        if missing:
            return False, f"object lacks required fields {missing}"
        for k, ps in param.get("properties", {}).items():
            if k in prod.get("properties", {}):
                ok, why = compatible(prod["properties"][k], ps)
                if not ok:
                    return False, f"field '{k}': {why}"
    return True, ""
