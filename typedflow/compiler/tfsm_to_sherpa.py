"""Compile TFSM data into real Sherpa transitions and bound tool actions."""

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, ValidationError
from sherpa_ai.actions.base import ActionArgument, BaseAction
from sherpa_ai.memory.belief import Belief
from sherpa_ai.memory.state_machine import SherpaStateMachine

from typedflow.catalog.errors import ToolTimeout, ToolUnavailable
from typedflow.catalog.registry import Catalog
from typedflow.compiler.guards import evaluate_guard
from typedflow.compiler.refs import bind
from typedflow.runtime.errors import RuntimeFailure

SCHEMA = json.loads((Path(__file__).parents[1] / "spec/tfsm_schema.json").read_text())


class BoundToolAction(BaseAction):
    """Use BaseAction's lifecycle, publishing only schema-valid tool results."""

    catalog: Any
    tool_name: str
    bindings: dict
    allowed_tools: set[str]

    def input_validation(self, **kwargs) -> dict:
        """Resolve refs strictly and bind literals before calling the tool."""
        return {k: bind(v, self.belief.get_dict()) for k, v in self.bindings.items()}

    def execute(self, **kwargs) -> Any:
        """Check permission and both contracts before BaseAction publishes output."""
        if self.tool_name not in self.allowed_tools or self.tool_name not in self.catalog:
            raise RuntimeFailure("tool_unavailable", f"Tool not allowed or registered: {self.tool_name}")
        contract = self.catalog.describe(self.tool_name)
        try:
            Draft202012Validator(contract["input_schema"]).validate(kwargs)
        except ValidationError as exc:
            raise RuntimeFailure("input_schema_violation", exc.message) from exc
        try:
            result = self.catalog.call(self.tool_name, **kwargs)
        except ToolTimeout as exc:
            raise RuntimeFailure("tool_timeout", str(exc)) from exc
        except ToolUnavailable as exc:
            raise RuntimeFailure("tool_unavailable", str(exc)) from exc
        except Exception as exc:
            raise RuntimeFailure("tool_error", str(exc)) from exc
        try:
            Draft202012Validator(contract["output_schema"]).validate(result)
        except ValidationError as exc:
            raise RuntimeFailure("output_schema_violation", exc.message) from exc
        return deepcopy(result)


def compile_tfsm(spec: dict, belief: Belief, catalog: Catalog,
                 allowed_tools: set[str] | None = None) -> SherpaStateMachine:
    """Compile a structurally safe TFSM without invoking the static validator.

    Static validity is the caller's decision; runtime tool checks always apply.
    Initial terminals are supported. Failed before-callbacks leave state intact.
    """
    spec = deepcopy(spec)
    Draft202012Validator(SCHEMA).validate(spec)
    states = {s["name"]: s for s in spec["states"]}
    if len(states) != len(spec["states"]) or spec["initial"] not in states:
        raise ValueError("Duplicate states or unknown initial state")
    if set(states) & {"*", "=", "+"}:
        raise ValueError("Sherpa wildcard state names are not TFSM states")
    pairs, ids = set(), set()
    for t in spec["transitions"]:
        if t["source"] not in states or t["dest"] not in states or states[t["source"]].get("terminal"):
            raise ValueError("Unknown transition endpoint or outgoing transition from a terminal")
        pair = (t["source"], t["trigger"])
        if pair in pairs or t["id"] in ids:
            raise ValueError("Duplicate transition id or trigger within a source")
        pairs.add(pair)
        ids.add(t["id"])
    permitted = set(catalog.registry) if allowed_tools is None else set(allowed_tools)
    actions = {}
    for t in spec["transitions"]:
        if a := t.get("action"):
            if a["output_key"] == "input":
                raise ValueError("Tool output cannot replace task inputs")
            args = [ActionArgument(name=k, source="belief", key=v["ref"])
                    for k, v in a["args"].items() if "ref" in v]
            actions[t["id"]] = BoundToolAction(
                name=f"act_{t['id']}", args=args, usage=t.get("description", ""), belief=belief,
                output_key=a["output_key"], tool_name=a["tool"], bindings=a["args"],
                catalog=catalog, allowed_tools=permitted,
            )
    machine = SherpaStateMachine(name=spec.get("name", "typedflow"),
                                 states=[{"name": s["name"], "description": s.get("description", "")}
                                         for s in spec["states"]],
                                 initial=spec["initial"], transitions=[], action_map={})
    for t in spec["transitions"]:
        machine.update_transition(t["trigger"], t["source"], t["dest"],
                                  conditions=lambda g=t.get("guard"): evaluate_guard(g, belief.get_dict()),
                                  action=actions.get(t["id"]))
    belief.state_machine = machine
    return machine
