"""Shared tool-call checks (V040-V048) used by the TFSM and DAG validators."""
from __future__ import annotations

from typing import Any, Callable

import jsonschema

from typedflow.catalog.registry import Catalog
from typedflow.validator.codes import Issue
from typedflow.validator.types import compatible, resolve_path

def check_tool_call(tool: str, args: dict, ptr: str, task: dict, catalog: Catalog,
                    revision: int | str, resolve_ref: Callable[[str], tuple[list[dict], str, str]],
                    ) -> list[Issue]:
    """Check one tool call. ``resolve_ref(ref)`` returns (producer schemas, code, message).

    ``code`` is '' when the ref resolves, otherwise V045/V046/V047.
    """
    out: list[Issue] = []

    def add(code, p, msg, hint):
        out.append(Issue(code=code, json_pointer=p, message=msg, hint=hint))

    spec = catalog.get(tool)
    if spec is None:
        add("V040", f"{ptr}/tool", f"tool '{tool}' is not in the catalog",
            "Use only tools listed under allowed_tools.")
        return out
    if tool not in task.get("allowed_tools", []):
        add("V041", f"{ptr}/tool", f"tool '{tool}' is not allowed for this task",
            "Use only tools listed under allowed_tools.")
    schema = catalog.describe(tool, revision)["input_schema"]
    props = schema.get("properties", {})
    for r in schema.get("required", []):
        if r not in args:
            add("V042", f"{ptr}/args", f"tool '{tool}' is missing required arg '{r}'",
                f"Provide '{r}' as a const or ref.")
    for a, v in args.items():
        ap = f"{ptr}/args/{a}"
        if a not in props:
            add("V043", ap, f"tool '{tool}' has no argument '{a}'",
                f"Allowed args: {sorted(props)}.")
            continue
        if "const" in v:
            try:
                jsonschema.validate(v["const"], props[a], cls=jsonschema.Draft202012Validator)
            except jsonschema.ValidationError as e:
                add("V044", ap, f"const for '{a}' violates the parameter schema: {e.message[:120]}",
                    "Use a value of the declared type/enum.")
        else:
            schemas, code, msg = resolve_ref(v["ref"])
            if code:
                add(code, ap, msg, "Reference only assigned keys and declared output fields.")
                continue
            for sch in schemas:
                ok, why = compatible(sch, props[a])
                if not ok:
                    add("V048", ap, f"ref '{v['ref']}' is incompatible with '{a}': {why}",
                        "Pass a value whose type matches the parameter, or insert a conversion tool.")
                    break
    return out


def resolve_in_schemas(ref: str, producers: dict[str, list[dict]], inputs: dict,
                       assigned: set[str] | None) -> tuple[list[dict], str, str]:
    """Resolve ``ref`` against producer schemas. ``assigned`` None skips V046."""
    parts = ref.split(".")
    if parts[0] == "input":
        if len(parts) < 2 or parts[1] not in inputs:
            return [], "V045", f"ref '{ref}' names an undeclared input"
        key, rest = f"input.{parts[1]}", parts[2:]
        schemas = [inputs[parts[1]]]
    else:
        key, rest = parts[0], parts[1:]
        if key not in producers:
            return [], "V045", f"ref '{ref}' root '{key}' is not an input or an output_key"
        schemas = producers[key]
    if assigned is not None and key not in assigned:
        return [], "V046", f"ref '{ref}' uses '{key}', which is not assigned on every path here"
    results = []
    for s in schemas:
        r, why = resolve_path(s, rest)
        if why:
            return [], "V047", f"ref '{ref}': {why}"
        results.append(r)
    return results, "", ""
