"""Specific, actionable hints for the most common generation mistakes.

The hint text is what the one guided regeneration sees, so a small model
needs a concrete instruction rather than "fix the field". Hints change only
wording, never what is accepted or rejected.
"""
from __future__ import annotations

from typedflow.validator.types import compatible


def logic_hint(code: str, original: str) -> str:
    """Dev-informed wording only; never changes a validator decision."""
    guidance = {
        "V022": "Remove unused states. If this state produces the final answer, mark it terminal success; otherwise connect it to the next step.",
        "V030": "Delete this unused state or connect it from initial through the tool-call transitions; declaring a state does not execute a tool.",
        "V031": "Connect this state to a success or abstained terminal. Every reachable branch needs a complete route to a terminal.",
        "V033": "Transitions are tried in listed order. Put guarded alternatives first and the single unguarded fallback last for this source state.",
        "V045": "Create this reference root with an earlier action.output_key, or use input.<declared_input>. A state name does not create a value. Include the tool call that produces it.",
        "V046": "Run the producing tool BEFORE this transition on EVERY path to its source. This transition's action cannot supply its own arguments or guard.",
        "V047": "Use the exact field from the producing tool's output schema. Do not infer field names from the objective or tool name.",
        "V050": "Evaluate the guard using values assigned before entering its source state; use declared fields and matching operand types. exists/not_exists has no value key.",
        "V060": "The output reference must be assigned on every success path. Branches returning the same shape can write the same output_key. Return the whole matching object, not a scalar field.",
    }
    return original + " " + guidance[code] if code in guidance else original


def schema_hint(pointer: str, fmt: str) -> str:
    """Hint for a JSON-schema (V001) error at ``pointer``."""
    if "/guard" in pointer:
        return ('A guard atom is {"ref": "<path>", "op": "<op>", "value": {"const": <json>}}: '
                '"value" must be wrapped in {"const": ...}, never a bare number or string, and '
                'exists/not_exists take no "value".')
    if pointer.endswith("/action"):
        return ('"action" must be an object {"tool", "args", "output_key"} or be left out completely; '
                'delete the "action" key instead of writing null.')
    if "/args" in pointer:
        return 'Every argument value must be exactly {"const": <json>} or {"ref": "<dot.path>"}.'
    if "output_key" in pointer or "/action" in pointer:
        return ('An action is {"tool": <allowed tool>, "args": {...}, "output_key": <identifier>}; '
                'output_key belongs inside the action. Omit "action" when no tool is needed.')
    return f"Fix the field so it matches the {fmt} schema."


def matching_keys(producers: dict[str, list[dict]], output_schema: dict | None) -> list[str]:
    """Names whose whole result already fits ``output_schema`` (node ids or output_keys)."""
    if not output_schema:
        return []
    return [key for key, schemas in producers.items()
            if schemas and all(compatible(s, output_schema)[0] for s in schemas)]


def output_hint(output_schema: dict | None, example_ref: str, producers: dict | None = None) -> str:
    """Hint for an output that does not match ``task.output_schema``."""
    if not output_schema:
        return "Produce an output matching task.output_schema."
    keys = matching_keys(producers or {}, output_schema)
    if keys:
        names = " or ".join(f'{{"ref": "{k}"}}' for k in keys[:2])
        return (f"The final output must have the shape of the task output schema. Your own steps already "
                f"produce a result of exactly that shape: set \"output\" to {names} (the whole result, "
                "not a field inside it).")
    kind = output_schema.get("type", "value")
    fields = ", ".join(output_schema.get("required") or output_schema.get("properties") or [])
    shape = f"an {kind} with the fields {fields}" if kind == "object" and fields else f"a {kind}"
    return (f"The final output must be {shape}. Point \"output\" at the WHOLE result that already has "
            f"this shape (for example {{\"ref\": \"{example_ref}\"}}), not at a single field inside it, "
            "and not at a list or number that still has to be wrapped.")
