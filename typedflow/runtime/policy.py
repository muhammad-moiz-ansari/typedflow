"""Deterministic first-enabled-transition policy for compiled TFSMs."""

from typing import Any

from sherpa_ai.actions.base import BaseAction
from sherpa_ai.memory.belief import Belief
from sherpa_ai.policies.base import BasePolicy, PolicyOutput

from typedflow.compiler.guards import evaluate_guard
from typedflow.runtime.errors import RuntimeFailure


class TransitionAction(BaseAction):
    """Fire a native Sherpa event without publishing its boolean as tool data."""

    machine: Any
    transition_id: str

    def execute(self, **kwargs) -> bool:
        """Use the event API even when a trigger name matches a model attribute."""
        return self.machine.sm.events[self.name].trigger(self.machine)


class GuardedPolicy(BasePolicy):
    """Check outgoing transitions in declaration order; make no model calls."""

    transitions: list[dict]

    def select_action(self, belief: Belief, **kwargs) -> PolicyOutput | None:
        """Stop after the first enabled guard, including actionless transitions.

        Inspect declarations directly: Sherpa.get_actions probes all guards and
        matches source prefixes, which does not implement TFSM short circuiting.
        Execution still fires the actual Sherpa event and its bound BaseAction.
        """
        machine = belief.state_machine
        for t in self.transitions:
            if t["source"] != machine.state:
                continue
            try:
                enabled = evaluate_guard(t.get("guard"), belief.get_dict())
            except RuntimeFailure as exc:
                exc.transition_id = t["id"]
                raise
            if enabled:
                return PolicyOutput(action=TransitionAction(
                    name=t["trigger"], args=[], usage=t.get("description", ""),
                    machine=machine, transition_id=t["id"]), args={})
        return None
