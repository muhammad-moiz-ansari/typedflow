"""Invalidate changed/removed outputs and find the earliest affected execution."""

from dataclasses import dataclass
from typedflow.repair.patch import diff


@dataclass(frozen=True)
class ResumePlan:
    """Belief keys to discard and the native state at which to resume."""

    invalidated: set[str]
    changed: set[str]
    state: str


def plan_resume(old: dict, new: dict, trace: list[dict], failing_state: str) -> ResumePlan:
    """Walk the union of old/new graphs, including removed transition outputs."""
    before = {t["id"]: t for t in old["transitions"]}
    after = {t["id"]: t for t in new["transitions"]}
    changed = {key for key in before.keys() | after.keys() if diff(before.get(key), after.get(key))}
    # State/output changes in a replan-like patch conservatively invalidate all.
    if old["states"] != new["states"] or old["output"] != new["output"]:
        changed |= before.keys() | after.keys()
    transitions = list(before.values()) + list(after.values())
    affected = [t for t in transitions if t["id"] in changed]
    seen = set()
    while affected:
        transition = affected.pop()
        marker = (transition["id"], transition["source"], transition["dest"])
        if marker in seen:
            continue
        seen.add(marker)
        affected.extend(t for t in transitions if t["source"] == transition["dest"])
    invalidated = {t["action"]["output_key"] for t in transitions
                   if "action" in t and (t["id"], t["source"], t["dest"]) in seen}
    resume = failing_state
    for event in trace:  # chronological: earliest, not most recent
        if "dest" not in event:
            continue
        transition = before.get(event.get("transition_id"))
        if transition and (transition["id"] in changed or transition.get("action", {}).get("output_key") in invalidated):
            resume = transition["source"]
            break
    return ResumePlan(invalidated, changed, resume)
