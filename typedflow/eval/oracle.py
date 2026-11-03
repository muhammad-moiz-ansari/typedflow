"""Judge answers and final side effects without consulting generated plans."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator


def _json(value: Any) -> str:
    def normalise(item):
        # JSON numbers have no int/float distinction; booleans remain distinct.
        if isinstance(item, float) and math.isfinite(item) and item.is_integer():
            return int(item)
        if isinstance(item, list):
            return [normalise(x) for x in item]
        if isinstance(item, dict):
            return {k: normalise(v) for k, v in item.items()}
        return item
    return json.dumps(normalise(value), sort_keys=True, allow_nan=False, separators=(",", ":"))


def matches(expected: Any, actual: Any, mode: str) -> bool:
    """Compare JSON values. Unknown modes are configuration errors, never passes."""
    if mode in {"exact", "ordered"}:
        return _json(expected) == _json(actual)
    if mode == "set":
        return (isinstance(expected, list) and isinstance(actual, list)
                and {_json(x) for x in expected} == {_json(x) for x in actual})
    if mode == "subset_keys":
        return (isinstance(expected, dict) and isinstance(actual, dict)
                and all(k in actual and matches(v, actual[k], "exact")
                        for k, v in expected.items()))
    if mode.startswith("abs_tol:"):
        tolerance = float(mode.split(":", 1)[1])
        if not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("absolute tolerance must be finite and nonnegative")
        return (type(expected) in (int, float) and type(actual) in (int, float)
                and math.isfinite(expected) and math.isfinite(actual)
                and abs(expected - actual) <= tolerance)
    raise ValueError(f"unknown comparison mode: {mode}")


@dataclass(frozen=True)
class OracleResult:
    passed: bool
    errors: tuple[str, ...]


def evaluate(task: dict, terminal: str | None, final_output: Any,
             final_store: dict) -> OracleResult:
    """Evaluate a run. Store tables map ids to final records, reset before each run.

    Side effects match the complete multiset of stored records, so extra writes
    also fail. Abstention requires no answer; answer schemas apply only to answers.
    """
    kind = task["expected"]["type"]
    if kind not in {"answer", "abstain"}:
        raise ValueError(f"unknown expectation: {kind}")
    errors = []
    required_terminal = "success" if kind == "answer" else "abstained"
    if terminal != required_terminal:
        errors.append(f"terminal: expected {required_terminal}, got {terminal}")
    if kind == "abstain":
        if final_output is not None:
            errors.append("abstention must not deliver an answer")
    else:
        validator = Draft202012Validator(task["output_schema"])
        if not validator.is_valid(final_output):
            errors.append("output does not satisfy task schema")
        if not isinstance(final_output, dict):
            errors.append("answer must be an object")
        else:
            for field, mode in task["compare"].items():
                if field not in task["expected"]["value"]:
                    raise ValueError(f"comparison field absent from reference: {field}")
                if field not in final_output or not matches(
                        task["expected"]["value"][field], final_output[field], mode):
                    errors.append(f"answer mismatch: {field}")
    records = []
    for table in final_store.values():
        if not isinstance(table, dict):
            raise ValueError("final store tables must map ids to records")
        records.extend(table.values())
    if sorted(map(_json, records)) != sorted(map(_json, task["expected_side_effects"])):
        errors.append("final side effects differ from reference")
    return OracleResult(not errors, tuple(errors))
