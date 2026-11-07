"""Pure patch, invalidation, context, budget and replay-policy tests."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from jsonschema import ValidationError

from typedflow.catalog import load_domains
from typedflow.repair.budget import BudgetLimits, RecoveryBudget
from typedflow.repair.controller import RepairController, neighborhood
from typedflow.repair.invalidation import plan_resume
from typedflow.repair.patch import apply_patch, diff, validate_proposal
from typedflow.repair.safety import WriteSafety
from typedflow.repair.session import proposal_feedback
from typedflow.runtime.errors import RuntimeFailure
from typedflow.runtime.monitor import FailureRecord


@pytest.fixture
def spec():
    return json.loads(Path("typedflow/baselines/manual/crm_order_count.json").read_text())


@pytest.mark.parametrize("kind", ["replace_action", "replace_arg", "set_guard", "add_state", "add_transition", "remove_transition"])
def test_all_patch_operations_are_pure(spec, kind):
    original = deepcopy(spec)
    transition = spec["transitions"][0]
    tid = transition["id"]
    operations = {
        "replace_action": {"op": kind, "transition_id": tid, "action": dict(transition["action"], tool="lookup_customer_backup")},
        "replace_arg": {"op": kind, "transition_id": tid, "arg": "email", "value": {"const": "gus@example.com"}},
        "set_guard": {"op": kind, "transition_id": tid, "guard": {"ref": "input.email", "op": "exists"}},
        "add_state": {"op": kind, "state": {"name": "extra"}},
        "add_transition": {"op": kind, "after_id": tid, "transition": dict(transition, id="extra", trigger="extra")},
        "remove_transition": {"op": kind, "transition_id": tid},
    }
    candidate = apply_patch(spec, [operations[kind]])
    assert candidate != spec and spec == original and diff(spec, candidate)
    if kind == "add_transition":
        assert candidate["transitions"][1]["id"] == "extra"
    if kind == "replace_arg":
        operations[kind]["value"]["const"] = "changed outside"
        assert candidate["transitions"][0]["action"]["args"]["email"]["const"] == "gus@example.com"


def test_transactional_patch_failure_and_schema_rejection(spec):
    original = deepcopy(spec)
    with pytest.raises(ValueError):
        apply_patch(spec, [{"op": "add_state", "state": {"name": "new"}},
                           {"op": "remove_transition", "transition_id": "unknown"}])
    assert spec == original
    for proposal in ({"decision": "execute_python", "reason": "bad"},
                     {"decision": "patch", "reason": "empty", "patch": []},
                     {"decision": "patch", "reason": "extra", "patch": [{"op": "remove_transition", "transition_id": "t1", "code": "bad"}]}):
        with pytest.raises(ValidationError):
            validate_proposal(proposal)
    assert diff({"flag": True}, {"flag": 1})


def test_proposal_feedback_bounds_large_schema_diagnostics():
    with pytest.raises(ValidationError) as caught:
        validate_proposal({"decision": "patch", "reason": "bad", "patch_operations": ["x" * 10000]})
    feedback = proposal_feedback(caught.value)
    assert len(feedback) <= 1200 and "Repair schema at /:" in feedback
    assert "Failed validating" not in feedback
    assert len(proposal_feedback(ValueError("x" * 10000))) == 1200


def chain():
    return {"states": [{"name": f"s{i}"} for i in range(5)], "initial": "s0", "output": {"ref": "k4"},
            "transitions": [{"id": f"t{i}", "source": f"s{i-1}", "dest": f"s{i}",
                             "action": {"tool": "read", "args": {"x": {"const": i}}, "output_key": f"k{i}"}}
                            for i in range(1, 5)]}


@pytest.mark.parametrize("removed", [False, True])
def test_earliest_resume_and_transitive_invalidation(removed):
    old = chain()
    new = deepcopy(old)
    if removed:
        new["transitions"].pop(1)
    else:
        new["transitions"][1]["action"]["args"]["x"] = {"const": 9}
    trace = [{"transition_id": f"t{i}", "state": f"s{i-1}", "dest": f"s{i}"} for i in range(1, 5)]
    plan = plan_resume(old, new, trace, "s4")
    assert plan.state == "s1" and plan.invalidated == {"k2", "k3", "k4"}
    assert "k1" not in plan.invalidated
    assert plan_resume(old, new, [], "s3").state == "s3"


@pytest.mark.parametrize("cap", [0, 1, 2, 4, 10])
def test_shared_budget_profiles_and_cap_sweep(cap):
    tf = BudgetLimits.load("configs/budgets.yaml", "TF", cap)
    e3 = BudgetLimits.load("configs/budgets.yaml", "E3", cap)
    assert (tf.repair_calls, tf.tool_calls, tf.recovery_tokens) == (cap, 20, 4000)
    assert (e3.repair_calls, e3.tool_calls, e3.recovery_tokens) == (cap, 60, 40000)


def test_budget_preflight_actual_overrun_missing_usage_and_cached_accounting():
    budget = RecoveryBudget(BudgetLimits(2, 3, 10))
    with pytest.raises(RuntimeFailure):
        budget.begin_call(11)
    assert budget.repair_calls == 0
    budget.begin_call(1)
    budget.record("repair", SimpleNamespace(in_tokens=7, out_tokens=5, latency_ms=10, cache_hit=True))
    assert budget.in_tokens + budget.out_tokens == 12 and budget.calls[0]["cache_hit"]
    with pytest.raises(RuntimeFailure):
        budget.check_usage()
    with pytest.raises(RuntimeFailure):
        budget.begin_call(1)
    assert budget.repair_calls == 1
    missing = RecoveryBudget(BudgetLimits())
    missing.begin_call(1)
    missing.record("replan", error="provider failed")
    assert not missing.usage_known and missing.calls[0]["in_tokens"] is None
    with pytest.raises(RuntimeFailure):
        missing.begin_call(1)
    with pytest.raises(RuntimeFailure):
        budget.check_tool(3)


def test_bounded_context_and_history_ablation(spec):
    catalog = load_domains()
    failure = FailureRecord("schema_drift", spec["transitions"][1]["id"], spec["transitions"][1]["source"],
                            "list_orders", {}, "drift")
    history = [{"step": i} for i in range(9)]
    args = (spec, failure, history, RecoveryBudget(BudgetLimits()), 2, catalog)
    context = RepairController().context(*args)
    assert context["history"] == history[-5:] and "spec" in context
    without = RepairController(include_history=False).context(*args)
    assert dict(context, history=None) == dict(without, history=None) and "history" not in without
    oversized = deepcopy(spec)
    oversized["name"] = "x" * 4001
    assert "spec" not in RepairController().context(oversized, *args[1:])
    selected = neighborhood(spec, failure)
    assert {t["id"] for t in selected["transitions"]} == {t["id"] for t in spec["transitions"]}
    focus = context["neighborhood"]
    assert focus["spec_ref"] == "spec"
    assert [t for t in context["spec"]["transitions"] if t["id"] in focus["transition_ids"]] == selected["transitions"]
    assert "transitions" in RepairController().context(oversized, *args[1:])["neighborhood"]


def test_conservative_write_safety_requires_identity_and_unchanged_args():
    catalog = load_domains()
    safety = WriteSafety(catalog)
    args = {"customer_id": "C-1007", "category": "delivery", "priority": "normal"}
    safety.remember("t1", "create_ticket", args)
    safety.check_call("t1", "create_ticket", args)
    with pytest.raises(RuntimeFailure, match="safely replay"):
        safety.check_call("t1", "create_ticket", dict(args, priority="high"))
    catalog.registry = dict(catalog.registry, create_ticket=replace(catalog.get("create_ticket"), fn=lambda **kwargs: {}))
    unknown = WriteSafety(catalog)
    unknown.remember("t1", "create_ticket", args)
    with pytest.raises(RuntimeFailure):
        unknown.check_call("t1", "create_ticket", args)
    with pytest.raises(RuntimeFailure, match="Replanning after writes"):
        safety.check_plan(chain(), chain(), replan=True)


def test_invalid_preflight_estimates_do_not_reserve_calls():
    budget = RecoveryBudget(BudgetLimits())
    for estimate in (-1, True, 1.5):
        with pytest.raises(ValueError):
            budget.begin_call(estimate)
    assert budget.repair_calls == 0
    with pytest.raises(ValueError):
        RepairController(output_tokens=0)
