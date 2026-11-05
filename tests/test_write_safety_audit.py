"""Audit pins for the conservative write-replay policy (S2).

Replay trust is granted by an explicit, audited list. These tests fail when a
new side-effect tool appears or the trusted set changes, so more replay trust
is never granted by accident.
"""
import pytest

from typedflow.catalog import load_domains
from typedflow.repair.safety import WriteSafety
from typedflow.runtime.errors import RuntimeFailure

AUDITED_WRITE_TOOLS = {"create_ticket", "escalate_ticket", "book_meeting"}
DOMAINS = ("crm", "product", "scheduling")


def side_effect_tools(catalog):
    return {name for name, tool in catalog.registry.items() if tool.side_effect}


@pytest.mark.parametrize("domain", DOMAINS)
def test_every_side_effect_tool_is_audited_and_trust_matches_exactly(domain):
    catalog = load_domains(("common", domain))
    writers = side_effect_tools(catalog)
    assert writers <= AUDITED_WRITE_TOOLS, f"unaudited write tool(s): {writers - AUDITED_WRITE_TOOLS}"
    assert WriteSafety(catalog).trusted == writers


def test_product_domain_declares_no_write_tools_of_its_own():
    product = {n for n, t in load_domains(("common", "product")).registry.items() if t.domain == "product"}
    assert product and not {n for n in product if load_domains(("common", "product")).get(n).side_effect}


@pytest.mark.parametrize("tool", sorted(AUDITED_WRITE_TOOLS))
def test_identical_replay_of_an_audited_write_is_allowed_but_changed_arguments_are_not(tool):
    catalog = load_domains(("common", "crm", "scheduling")) if tool == "book_meeting" else load_domains(("common", "crm"))
    safety = WriteSafety(catalog)
    args = {"a": 1}
    safety.remember("t1", tool, args)
    safety.check_call("t1", tool, dict(args))
    with pytest.raises(RuntimeFailure, match="safely replay"):
        safety.check_call("t1", tool, {"a": 2})


def test_unaudited_tools_are_refused_even_with_identical_arguments():
    catalog = load_domains(("common", "product"))
    safety = WriteSafety(catalog)
    safety.remember("t1", "some_new_write_tool", {"x": 1})
    with pytest.raises(RuntimeFailure, match="safely replay"):
        safety.check_call("t1", "some_new_write_tool", {"x": 1})


def test_replan_after_any_write_and_rewinding_an_untrusted_write_are_refused():
    safety = WriteSafety(load_domains(("common", "crm")))
    spec = {"transitions": [{"id": "t1", "action": {"tool": "x", "output_key": "k"}}]}
    safety.remember("t1", "x", {})
    with pytest.raises(RuntimeFailure, match="Replanning after writes"):
        safety.check_plan(spec, spec, replan=True)
    with pytest.raises(RuntimeFailure, match="untrusted write"):
        safety.check_resume(spec, invalidated={"k"}, changed=set())
    with pytest.raises(RuntimeFailure, match="already wrote"):
        safety.check_plan(spec, {"transitions": [{"id": "t1", "action": {"tool": "y"}}]})
