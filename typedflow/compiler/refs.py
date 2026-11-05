"""Strict JSON reference resolution, including nonnegative list indexes."""

from copy import deepcopy
from typing import Any

from typedflow.runtime.errors import RuntimeFailure


def resolve(data: dict, path: str) -> Any:
    """Resolve a dot path without attribute access or implicit missing values."""
    current: Any = data
    try:
        for part in path.split("."):
            if isinstance(current, dict):
                current = current[part]
            elif isinstance(current, list) and part.isascii() and part.isdecimal():
                current = current[int(part)]
            else:
                raise KeyError(part)
    except (KeyError, IndexError, ValueError) as exc:
        raise RuntimeFailure("ref_resolution_error", f"Missing reference: {path}") from exc
    return current


def bind(value: dict, data: dict) -> Any:
    """Copy a literal or resolved reference so a tool cannot mutate the belief."""
    return deepcopy(value["const"] if "const" in value else resolve(data, value["ref"]))
