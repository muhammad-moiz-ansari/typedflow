"""Shared data tools available in every domain."""
from __future__ import annotations

from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import tool

_ITEMS = {"type": "array", "items": {"type": "object"}}
_ITEMS_OUT = {"type": "object", "required": ["items"], "properties": {"items": _ITEMS}}
_OPS = ["==", "!=", "<", "<=", ">", ">="]


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


@tool("filter_items", "common",
      {"type": "object", "required": ["items", "field", "op", "value"],
       "properties": {"items": _ITEMS, "field": {"type": "string"},
                      "op": {"type": "string", "enum": _OPS}, "value": {}}},
      _ITEMS_OUT)
def filter_items(items, field, op, value):
    """Keep items whose ``field`` satisfies ``op value``."""
    def keep(it):
        a = it.get(field)
        if op == "==":
            return a == value
        if op == "!=":
            return a != value
        if not (_num(a) and _num(value)) and not (isinstance(a, str) and isinstance(value, str)):
            return False
        return {"<": a < value, "<=": a <= value, ">": a > value, ">=": a >= value}[op]
    if op not in _OPS:
        raise ToolError(f"bad op {op}")
    return {"items": [it for it in items if keep(it)]}


@tool("sort_items", "common",
      {"type": "object", "required": ["items", "field", "order"],
       "properties": {"items": _ITEMS, "field": {"type": "string"},
                      "order": {"type": "string", "enum": ["asc", "desc"]}}},
      _ITEMS_OUT)
def sort_items(items, field, order):
    """Sort items by ``field`` (stable)."""
    if order not in ("asc", "desc"):
        raise ToolError("bad order")
    return {"items": sorted(items, key=lambda it: it[field], reverse=(order == "desc"))}


@tool("take_top", "common",
      {"type": "object", "required": ["items", "k"],
       "properties": {"items": _ITEMS, "k": {"type": "integer"}}}, _ITEMS_OUT)
def take_top(items, k):
    """First ``k`` items."""
    return {"items": list(items)[: max(int(k), 0)]}


@tool("count_items", "common",
      {"type": "object", "required": ["items"], "properties": {"items": _ITEMS}},
      {"type": "object", "required": ["count"], "properties": {"count": {"type": "integer"}}})
def count_items(items):
    """Number of items."""
    return {"count": len(items)}


@tool("sum_field", "common",
      {"type": "object", "required": ["items", "field"],
       "properties": {"items": _ITEMS, "field": {"type": "string"}}},
      {"type": "object", "required": ["total"], "properties": {"total": {"type": "number"}}})
def sum_field(items, field):
    """Sum of a numeric field."""
    return {"total": round(sum(it[field] for it in items), 2)}


@tool("pluck", "common",
      {"type": "object", "required": ["items", "field"],
       "properties": {"items": _ITEMS, "field": {"type": "string"}}},
      {"type": "object", "required": ["values"],
       "properties": {"values": {"type": "array", "items": {"type": "string"}}}})
def pluck(items, field):
    """List of a string-valued field across items."""
    return {"values": [it[field] for it in items]}
