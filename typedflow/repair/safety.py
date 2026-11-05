"""Conservative write replay policy for local catalog tools."""

from copy import deepcopy
import json

from typedflow.runtime.errors import RuntimeFailure


class WriteSafety:
    """Permit repeated writes only for an explicitly trusted idempotent function.

    Default trust is limited to audited CRM/scheduling functions, not their names.
    Changed arguments at an already-written transition are refused. Replanning
    after an executed write is refused because old effects cannot be undone.
    """

    def __init__(self, catalog, trusted_tools: frozenset[str] = frozenset()):
        self.catalog = catalog
        self.trusted = set(trusted_tools)
        from typedflow.catalog.domains.crm import tools
        for name in ("create_ticket", "escalate_ticket"):
            spec = catalog.get(name)
            if spec is not None and spec.fn is getattr(tools, name):
                self.trusted.add(name)
        if catalog.get("book_meeting") is not None:
            from typedflow.catalog.domains.scheduling.tools import book_meeting
            if catalog.get("book_meeting").fn is book_meeting:
                self.trusted.add("book_meeting")
        self.writes: dict[str, tuple[str, dict]] = {}

    def check_call(self, transition_id: str, tool: str, args: dict) -> None:
        """Refuse changed or untrusted replay before another tool invocation."""
        previous = self.writes.get(transition_id)
        if previous is not None and (json.dumps(previous, sort_keys=True) != json.dumps((tool, args), sort_keys=True)
                                     or tool not in self.trusted):
            raise RuntimeFailure("unsafe_replay", "Cannot safely replay this write or change its arguments")

    def remember(self, transition_id: str, tool: str, args: dict) -> None:
        """Retain attempted real writes, including exceptions after a possible write."""
        self.writes[transition_id] = (tool, deepcopy(args))

    def check_plan(self, old: dict, candidate: dict, *, replan: bool = False) -> None:
        """Reject removal/rewriting of already-written actions before installation."""
        if replan and self.writes:
            raise RuntimeFailure("unsafe_replay", "Replanning after writes requires a domain replay policy")
        before = {t["id"]: t for t in old["transitions"]}
        after = {t["id"]: t for t in candidate["transitions"]}
        for transition_id in self.writes:
            if before.get(transition_id, {}).get("action") != after.get(transition_id, {}).get("action"):
                raise RuntimeFailure("unsafe_replay", "Cannot remove or change an action that already wrote")

    def check_resume(self, spec: dict, invalidated: set[str], changed: set[str]) -> None:
        """Reject a rewind through untrusted writes before any replacement work."""
        for transition in spec["transitions"]:
            previous = self.writes.get(transition["id"])
            action = transition.get("action", {})
            if previous and previous[0] not in self.trusted and (
                    transition["id"] in changed or action.get("output_key") in invalidated):
                raise RuntimeFailure("unsafe_replay", "Cannot rewind through an untrusted write")
