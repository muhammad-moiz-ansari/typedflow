"""Real Sherpa execution tests; install the optional Sherpa extra to run these."""

import asyncio
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires the pinned Sherpa optional dependency")

# The pinned Sherpa agents package eagerly imports its unused citation validator,
# which downloads punkt_tab at import time. Suppress only that resource fetch;
# the state machine, actions, belief, policy and agent classes are all real.
with patch("nltk.download", return_value=False):
    from sherpa_ai.actions.base import BaseAction
    from sherpa_ai.agents.base import BaseAgent
from sherpa_ai.memory.belief import Belief
from sherpa_ai.memory.state_machine import SherpaStateMachine
from sherpa_ai.policies.base import BasePolicy

from typedflow.catalog import load_domains, store
from typedflow.catalog.errors import ToolTimeout, ToolUnavailable
from typedflow.catalog.registry import Catalog
from typedflow.compiler.guards import evaluate_guard
from typedflow.compiler.refs import resolve
from typedflow.compiler.tfsm_to_sherpa import compile_tfsm
from typedflow.generator.generator import Generator
from typedflow.generator.llm_protocol import LLMResult
from typedflow.runtime.agent import TypedFlowAgent, run_workflow
from typedflow.runtime.errors import RuntimeFailure
from typedflow.runtime.policy import GuardedPolicy
from typedflow.validator.tfsm import validate

DEV = [json.loads(line) for line in Path("data/tasks/crm/dev.jsonl").read_text().splitlines()]
CATALOG = load_domains()


def manual(task):
    return json.loads(Path(f"typedflow/baselines/manual/crm_{task['template']}.json").read_text())


def small_spec():
    return {"spec_version": "tfsm/1", "inputs": {"value": {"type": "integer"}}, "initial": "start",
            "states": [{"name": "start"}, {"name": "done", "terminal": "success"}],
            "transitions": [{"id": "first", "trigger": "go", "source": "start", "dest": "done"}],
            "output": {"ref": "input.value"}, "limits": {"max_steps": 1, "max_visits_per_state": 1}}


@pytest.mark.parametrize("task", DEV, ids=lambda t: t["task_id"])
def test_manual_crm_real_sherpa(task):
    spec = manual(task)
    assert validate(spec, task).valid
    agent = TypedFlowAgent(spec=spec, inputs=task["inputs"], task=task)
    result = agent.run()
    assert isinstance(agent, BaseAgent) and isinstance(agent.policy, BasePolicy)
    assert isinstance(agent.belief, Belief) and isinstance(agent.belief.state_machine, SherpaStateMachine)
    assert result.terminal == "success", result
    assert result.final_output == task["expected"]["value"]
    expected = task["expected_side_effects"]
    assert sorted(result.final_store["tickets"].values(), key=lambda t: t["ticket_id"]) == sorted(expected, key=lambda t: t["ticket_id"])
    assert result.final_store["meetings"] == {} and not result.runtime_failure
    assert all(e["dest"] for e in result.trace)


def test_stub_generated_and_dag_share_real_runtime():
    task = DEV[0]

    class Stub:
        def complete(self, messages, purpose, rep=0):
            return LLMResult(json.dumps(manual(task)), 10, 5)

    generated = Generator(Stub()).generate(task)
    assert generated.valid
    result = run_workflow(generated.spec, task["inputs"], task=task)
    dag = {"spec_version": "tfdag/1", "inputs": {"email": {"type": "string"}}, "nodes": [
        {"id": "a", "tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "deps": []},
        {"id": "b", "tool": "list_orders", "args": {"customer_id": {"ref": "a.customer_id"}}, "deps": ["a"]},
        {"id": "c", "tool": "count_items", "args": {"items": {"ref": "b.orders"}}, "deps": ["b"]}],
           "output": {"ref": "c"}}
    dag_result = run_workflow(dag, task["inputs"], task=task)
    assert result.terminal == dag_result.terminal == "success"
    assert result.final_output == dag_result.final_output == {"count": 4}
    assert [e["tool"] for e in result.trace] == [e["tool"] for e in dag_result.trace]


def test_order_actionless_initial_terminal_and_async():
    spec = small_spec()
    # A later missing ref must never be probed after the first enabled edge.
    later = dict(spec["transitions"][0], id="later", trigger="later",
                 guard={"ref": "missing", "op": "==", "value": {"const": 1}})
    spec["transitions"].append(later)
    result = run_workflow(spec, {"value": 7})
    assert result.terminal == "success" and result.final_output == 7
    assert [e["transition_id"] for e in result.trace] == ["first"]
    spec["initial"], spec["transitions"] = "done", []
    result = asyncio.run(TypedFlowAgent(spec=spec, inputs={"value": 8}).async_run())
    assert result.terminal == "success" and result.final_output == 8 and not result.trace
    spec["states"][1]["terminal"] = "abstained"
    spec["output"]["ref"] = "missing"
    assert run_workflow(spec, {"value": 8}).final_output is None


@pytest.mark.parametrize(("op", "left", "right", "expected"), [
    ("==", "same", "same", True), ("!=", "a", "b", True),
    ("<", 1, 2, True), ("<=", 2, 2, True), (">", 3, 2, True), (">=", 2.0, 2, True),
    ("len==", [1, 2], 2, True), ("len>", "abc", 2, True), ("len<", [], 1, True),
    ("==", None, None, True), ("==", False, False, True), ("!=", 1, 1, False),
])
def test_guard_operators(op, left, right, expected):
    assert evaluate_guard({"ref": "x", "op": op, "value": {"ref": "y"}}, {"x": left, "y": right}) is expected


def test_guard_combinators_existence_and_strict_refs():
    data = {"input": {"items": [{"value": None}]}}
    assert resolve(data, "input.items.0.value") is None
    exists = {"ref": "input.items.0.value", "op": "exists"}
    missing = {"ref": "input.items.9", "op": "not_exists"}
    assert evaluate_guard({"all": [exists, missing, {"not": {"any": []}}]}, data)
    assert not evaluate_guard({"not": {"any": [exists]}}, data)
    for path in ("input.items.-1", "input.items.9", "input.items.0.value.x"):
        with pytest.raises(RuntimeFailure, match="Missing reference"):
            resolve(data, path)
    with pytest.raises(RuntimeFailure, match="Missing reference"):
        evaluate_guard({"ref": "missing", "op": "==", "value": {"const": 1}}, data)
    with pytest.raises(RuntimeFailure, match="numeric"):
        evaluate_guard({"ref": "x", "op": ">", "value": {"const": 1}}, {"x": True})


@pytest.mark.parametrize(("mode", "reason", "completed"), [("dead", "no_enabled_transition", 0),
                                                          ("ref", "ref_resolution_error", 0),
                                                          ("loop", "loop_limit", 2),
                                                          ("steps", "step_limit", 2)])
def test_dead_end_reference_and_limits(mode, reason, completed):
    spec = small_spec()
    if mode == "dead":
        spec["transitions"] = []
    elif mode == "ref":
        spec["transitions"][0]["guard"] = {"ref": "missing", "op": "==", "value": {"const": 1}}
    else:
        spec["transitions"][0]["dest"] = "start"
        spec["limits"] = {"max_steps": 2 if mode == "steps" else 10,
                          "max_visits_per_state": 10 if mode == "steps" else 3}
    result = run_workflow(spec, {"value": 0})
    assert result.runtime_failure and result.end_reason == reason and result.final_output is None
    assert len([e for e in result.trace if "dest" in e]) == completed


@pytest.mark.parametrize(("failure", "reason"), [
    ("invalid_output", "output_schema_violation"), ("permission", "tool_unavailable"),
    ("input", "input_schema_violation"), ("missing_ref", "ref_resolution_error"),
    (ToolTimeout("slow"), "tool_timeout"), (ToolUnavailable("gone"), "tool_unavailable"),
    (RuntimeError("boom"), "tool_error"),
])
def test_failed_action_retains_source_and_publishes_no_output(failure, reason):
    task = deepcopy(DEV[0])
    spec = manual(task)
    tool = CATALOG.get("get_customer")
    invoked = []

    def broken(**kwargs):
        invoked.append(kwargs)
        if isinstance(failure, Exception):
            raise failure
        return {"invalid": True}

    catalog = Catalog(dict(CATALOG.registry, get_customer=replace(tool, fn=broken)))
    if failure == "permission":
        task["allowed_tools"].remove("get_customer")
    if failure == "input":
        spec["transitions"][0]["action"]["args"]["email"] = {"const": 123}
    if failure == "missing_ref":
        spec["transitions"][0]["action"]["args"]["email"] = {"ref": "input.missing"}
    agent = TypedFlowAgent(spec=spec, inputs=task["inputs"], catalog=catalog, task=task)
    result = agent.run()
    assert result.end_reason == reason and result.runtime_failure and result.final_output is None
    assert result.state == agent.belief.state_machine.state == "start"
    assert "customer" not in result.belief
    assert not any(e.event_type == "action_finish" for e in agent.belief.internal_events)
    if failure in ("permission", "input", "missing_ref"):
        assert not invoked


def test_compiled_actions_and_run_isolation():
    task = DEV[-1]
    spec = manual(task)
    a, b = Belief(), Belief()
    first = compile_tfsm(spec, a, CATALOG)
    other = compile_tfsm(small_spec(), b, CATALOG)
    assert first.explicit_transitions is not other.explicit_transitions
    assert "go" not in first.explicit_transitions
    action = first.sm.events["get_customer"].transitions["start"][0].before[0]
    assert isinstance(action, BaseAction)
    assert action.args[0].source == "belief" and action.args[0].key == "input.email"
    assert isinstance(GuardedPolicy(transitions=[]), BasePolicy)
    agent = TypedFlowAgent(spec=spec, inputs=task["inputs"], task=task)
    result = agent.run()
    previous_machine, previous_belief = agent.belief.state_machine, agent.belief
    again = agent.run()
    assert result.final_output == again.final_output and result.trace == again.trace
    assert previous_machine is not agent.belief.state_machine and previous_belief is not agent.belief
    empty = run_workflow(small_spec(), {"value": 1})
    assert empty.final_store == {"tickets": {}, "meetings": {}}
    assert result.final_store["tickets"]  # later reset did not mutate this snapshot
    store.STORE["tickets"]["extra"] = {}
    assert not empty.final_store["tickets"]


def test_empty_dag_abstains_and_runtime_checks_survive_no_static_validation():
    dag = {"spec_version": "tfdag/1", "inputs": {}, "nodes": [], "output": {"ref": "missing"}}
    result = run_workflow(dag, {})
    assert result.terminal == "abstained" and result.final_output is None and not result.runtime_failure
    spec = small_spec()
    spec["limits"]["max_steps"] = 0
    assert run_workflow(spec, {"value": 0}).end_reason == "invalid_limits"
    spec = small_spec()
    spec["transitions"].append(deepcopy(spec["transitions"][0]))
    assert run_workflow(spec, {"value": 0}).end_reason == "invalid_spec"


@pytest.mark.parametrize(("value", "terminal"), [(1, "success"), (-1, "abstained")])
def test_native_guarded_branch_and_fallback(value, terminal):
    spec = small_spec()
    spec["states"].append({"name": "abstain", "terminal": "abstained"})
    spec["transitions"][0]["guard"] = {"ref": "input.value", "op": ">", "value": {"const": 0}}
    spec["transitions"].append({"id": "fallback", "trigger": "otherwise", "source": "start", "dest": "abstain"})
    result = run_workflow(spec, {"value": value})
    assert result.terminal == terminal and not result.runtime_failure
    assert result.final_output == (value if terminal == "success" else None)


def test_invalid_write_output_preserves_side_effect_without_publishing():
    task = DEV[-1]
    spec = manual(task)
    original = CATALOG.get("create_ticket")

    def write_then_bad_output(**kwargs):
        original.fn(**kwargs)
        return {"bad": True}

    catalog = Catalog(dict(CATALOG.registry, create_ticket=replace(original, fn=write_then_bad_output)))
    agent = TypedFlowAgent(spec=spec, inputs=task["inputs"], task=task, catalog=catalog)
    result = agent.run()
    assert result.end_reason == "output_schema_violation" and result.state == "s3b"
    assert agent.belief.state_machine.state == "s3b"
    assert result.final_output is None and "ticket" not in result.belief
    assert list(result.final_store["tickets"].values()) == task["expected_side_effects"]
    assert result.trace[-1]["transition_id"] == "t5" and result.trace[-1]["args"]["category"] == "delivery"


def test_interleaved_machines_have_independent_native_state_and_output():
    task = DEV[0]
    spec = manual(task)
    a, b = Belief(), Belief()
    first, second = compile_tfsm(spec, a, CATALOG), compile_tfsm(spec, b, CATALOG)
    a.set("input", deepcopy(task["inputs"]))
    b.set("input", {"email": "ben@example.com"})
    policy = GuardedPolicy(transitions=spec["transitions"])
    policy.select_action(a).action()
    assert first.state == spec["transitions"][0]["dest"]
    assert second.state == "start" and not b.has("customer")
    policy.select_action(b).action()
    assert a.get("customer.customer_id") != b.get("customer.customer_id")
    assert first.explicit_transitions is not second.explicit_transitions


def test_runtime_success_is_independent_of_oracle_answer():
    task = deepcopy(DEV[0])
    task["expected"]["value"] = {"count": 999}
    result = run_workflow(manual(task), task["inputs"], task=task)
    assert result.terminal == "success" and not result.runtime_failure
    assert result.final_output == {"count": 4}  # the evaluator must decide oracle_pass
