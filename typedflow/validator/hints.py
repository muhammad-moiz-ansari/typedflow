"""Specific, actionable hints for the most common generation mistakes.

The hint text is what the one guided regeneration sees, so a small model
needs a concrete instruction rather than "fix the field". Hints change only
wording, never what is accepted or rejected.
"""
from __future__ import annotations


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


def output_hint(output_schema: dict | None, example_ref: str) -> str:
    """Hint for an output that does not match ``task.output_schema``."""
    if not output_schema:
        return "Produce an output matching task.output_schema."
    kind = output_schema.get("type", "value")
    fields = ", ".join(output_schema.get("required") or output_schema.get("properties") or [])
    shape = f"an {kind} with the fields {fields}" if kind == "object" and fields else f"a {kind}"
    return (f"The final output must be {shape}. Point \"output\" at the WHOLE result that already has "
            f"this shape (for example {{\"ref\": \"{example_ref}\"}}), not at a single field inside it, "
            "and not at a list or number that still has to be wrapped.")
