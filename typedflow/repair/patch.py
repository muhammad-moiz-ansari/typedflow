"""Pure patch operations and deterministic JSON-pointer diffs."""

from copy import deepcopy
import json
from pathlib import Path

from jsonschema import Draft202012Validator


def validate_proposal(proposal: dict) -> None:
    """Validate controller decisions as data, never executable instructions."""
    schema = json.loads((Path(__file__).parents[1] / "spec/patch_schema.json").read_text())
    Draft202012Validator(schema).validate(proposal)


def apply_patch(spec: dict, operations: list[dict]) -> dict:
    """Apply all six operations to a copy; failures leave the input intact."""
    validate_proposal({"decision": "patch", "reason": "apply", "patch": operations})
    candidate = deepcopy(spec)
    for op in operations:
        kind = op["op"]
        if kind == "add_state":
            if any(s["name"] == op["state"]["name"] for s in candidate["states"]):
                raise ValueError("Cannot add an existing state")
            candidate["states"].append(deepcopy(op["state"]))
            continue
        if kind == "add_transition":
            if any(t["id"] == op["transition"]["id"] for t in candidate["transitions"]):
                raise ValueError("Cannot add an existing transition")
            index = next((i for i, t in enumerate(candidate["transitions"]) if t["id"] == op["after_id"]), None)
            if index is None:
                raise ValueError("Unknown after_id")
            candidate["transitions"].insert(index + 1, deepcopy(op["transition"]))
            continue
        transition = next((t for t in candidate["transitions"] if t["id"] == op["transition_id"]), None)
        if transition is None:
            raise ValueError("Unknown transition_id")
        if kind == "replace_action":
            transition["action"] = deepcopy(op["action"])
        elif kind == "replace_arg":
            if "action" not in transition:
                raise ValueError("Cannot replace an argument on an actionless transition")
            transition["action"]["args"][op["arg"]] = deepcopy(op["value"])
        elif kind == "set_guard":
            transition["guard"] = deepcopy(op["guard"])
        elif kind == "remove_transition":
            candidate["transitions"].remove(transition)
    return candidate


def diff(old, new, path: str = "") -> list[dict]:
    """Return a deterministic JSON Patch-style structural diff."""
    if json.dumps(old, sort_keys=True) == json.dumps(new, sort_keys=True):
        return []
    if isinstance(old, dict) and isinstance(new, dict):
        result = []
        for key in sorted(old.keys() | new.keys()):
            pointer = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in new:
                result.append({"op": "remove", "path": pointer})
            elif key not in old:
                result.append({"op": "add", "path": pointer, "value": deepcopy(new[key])})
            else:
                result.extend(diff(old[key], new[key], pointer))
        return result
    return [{"op": "replace", "path": path, "value": deepcopy(new)}]
