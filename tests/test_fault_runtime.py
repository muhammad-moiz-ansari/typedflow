"""Fault injection acceptance tests using the actual pinned Sherpa engine."""

from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires the pinned Sherpa optional dependency")
with patch("nltk.download", return_value=False):
    from typedflow.runtime.agent import TypedFlowAgent, run_workflow

from typedflow.runtime.faults import CLASSES, FaultConfig, scheduled_fault

DEV = [json.loads(line) for line in Path("data/tasks/crm/dev.jsonl").read_text().splitlines()]


def manual(task):
    return json.loads(Path(f"typedflow/baselines/manual/crm_{task['template']}.json").read_text())


@pytest.mark.parametrize("task", DEV, ids=lambda t: t["task_id"])
def test_zero_fault_crm_is_unchanged(task):
    spec = manual(task)
    default = run_workflow(spec, task["inputs"], task=task)
    explicit = run_workflow(spec, task["inputs"], task=task,
                            fault_config=FaultConfig(task_id=task["task_id"], rate=0))
    assert default.to_dict() == explicit.to_dict()
    assert default.final_output == task["expected"]["value"] and default.terminal == "success"
    assert list(default.final_store["tickets"].values()) == task["expected_side_effects"]
    assert not default.faults_realised and not default.failures and default.recoverable is None
    assert default.tool_calls == sum("action" in t for t in spec["transitions"] if t["id"] in
                                     {event["transition_id"] for event in default.trace})
    assert not any(event["fault_injected"] for event in default.trace)


def test_scripted_drift_stops_at_intended_transition_with_controller_context(monkeypatch, tmp_path):
    task = DEV[0]
    spec = manual(task)
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "schema_drift" if tool == "list_orders" and k == 1 else None)
    config = FaultConfig(task_id=task["task_id"], rate=0.25)
    agent = TypedFlowAgent(spec=spec, inputs=task["inputs"], task=task, fault_config=config)
    result = agent.run()
    failed = next(t for t in spec["transitions"] if t.get("action", {}).get("tool") == "list_orders")
    output_key = failed["action"]["output_key"]
    assert result.end_reason == "schema_drift" and result.runtime_failure
    assert result.state == agent.belief.state_machine.state == failed["source"]
    assert output_key not in result.belief and "customer" in result.belief
    record, = result.failures
    assert record.transition_id == failed["id"] and record.state == failed["source"]
    assert record.tool == "list_orders" and record.args["customer_id"]
    assert "orders" in record.declared_schema["required"] and "order_list" in record.live_schema["required"]
    assert record.observed_output["order_list"] and record.output_observed
    assert result.final_output is None and result.tool_calls == 2 and result.recoverable is True
    assert result.trace[-1]["fault_injected"] and result.trace[-1]["failure_record"]["class"] == "schema_drift"
    assert result.faults_realised == [{"tool": "list_orders", "k": 1, "class": "schema_drift",
                                       "recoverable": True, "trigger_k": 1, "persistent": True}]
    assert json.loads(json.dumps(result.to_dict()))["failures"][0]["class"] == "schema_drift"
    (tmp_path / "scripted-drift.json").write_text(json.dumps({
        "evidence_type": "scripted_acceptance_test", "schedule_override": "list_orders call 1: schema_drift",
        "result": result.to_dict()}, indent=2), encoding="utf-8")
    first_injector = agent.monitor.injector
    replay = agent.run()
    assert replay.to_dict() == result.to_dict() and first_injector is not agent.monitor.injector


@pytest.mark.parametrize(("fault", "kind"), [("timeout", "tool_timeout"),
                                              ("malformed_output", "output_schema_violation")])
def test_scripted_transient_fault_is_logged_at_first_transition(monkeypatch, tmp_path, fault, kind):
    task = DEV[0]
    spec = manual(task)
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: fault if tool == "get_customer" and k == 1 else None)
    result = run_workflow(spec, task["inputs"], task=task,
                          fault_config=FaultConfig(task_id=task["task_id"], rate=0.25))
    assert result.end_reason == kind and result.state == "start" and result.final_output is None
    assert result.tool_calls == 1 and len(result.failures) == len(result.faults_realised) == 1
    assert result.failures[0].transition_id == spec["transitions"][0]["id"]
    assert "customer" not in result.belief and result.recoverable is True
    assert not result.faults_realised[0]["persistent"]
    (tmp_path / f"scripted-{fault}.json").write_text(json.dumps({
        "evidence_type": "scripted_acceptance_test", "schedule_override": f"get_customer call 1: {fault}",
        "result": result.to_dict()}, indent=2), encoding="utf-8")


@pytest.mark.parametrize("fault", CLASSES)
def test_real_sha256_schedule_reaches_native_engine(fault):
    task = DEV[0]
    config = next(FaultConfig(task_id=task["task_id"], rate=1, seed=seed)
                  for seed in range(4015, 4215)
                  if scheduled_fault(FaultConfig(task_id=task["task_id"], rate=1, seed=seed), "get_customer", 1) == fault)
    result = run_workflow(manual(task), task["inputs"], task=task, fault_config=config)
    assert result.faults_realised[0]["class"] == fault
    assert result.state == "start" and result.runtime_failure and result.tool_calls == 1
    assert result.fault_config == config.to_dict()
    assert result.to_dict() == run_workflow(manual(task), task["inputs"], task=task, fault_config=config).to_dict()


def minimal():
    return {"spec_version": "tfsm/1", "inputs": {}, "initial": "start",
            "states": [{"name": "start"}, {"name": "done", "terminal": "success"}],
            "transitions": [{"id": "t1", "trigger": "go", "source": "start", "dest": "done"}],
            "output": {"ref": "missing"}, "limits": {"max_steps": 1, "max_visits_per_state": 10}}


@pytest.mark.parametrize("kind", ["ref_resolution_error", "no_enabled_transition", "step_limit",
                                  "loop_limit", "invalid_limits"])
def test_non_tool_failures_have_structured_records(kind):
    spec = minimal()
    if kind == "no_enabled_transition":
        spec["transitions"] = []
    elif kind in ("step_limit", "loop_limit"):
        spec["transitions"][0]["dest"] = "start"
        if kind == "loop_limit":
            spec["limits"]["max_visits_per_state"] = 1
    elif kind == "invalid_limits":
        spec["limits"]["max_steps"] = 0
    result = run_workflow(spec, {})
    assert result.end_reason == kind and result.failures[0].failure_class == kind
    assert result.tool_calls == 0 and not result.faults_realised
    assert result.trace[-1]["failure_record"] == result.failures[0].to_dict()


def test_task_identity_mismatch_is_rejected_before_execution():
    task = DEV[0]
    result = run_workflow(manual(task), task["inputs"], task=task,
                          fault_config=FaultConfig(task_id="different", rate=0.25))
    assert result.end_reason == "invalid_fault_config" and result.tool_calls == 0
    assert not result.experiment_valid


def test_injected_malformed_write_preserves_store_and_invalid_output(monkeypatch):
    task = DEV[-1]
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "malformed_output" if tool == "create_ticket" else None)
    result = run_workflow(manual(task), task["inputs"], task=task,
                          fault_config=FaultConfig(task_id=task["task_id"], rate=0.25))
    record, = result.failures
    assert record.tool == "create_ticket" and record.output_observed and record.store_changed
    assert result.state == "s3b" and "ticket" not in result.belief and result.final_output is None
    assert list(result.final_store["tickets"].values()) == task["expected_side_effects"]
    assert record.store_after == result.final_store
    snapshot = deepcopy(result.to_dict())
    run_workflow(minimal(), {})
    assert result.to_dict() == snapshot


def test_unsupported_drift_marks_native_run_unsuitable_for_experiments(monkeypatch):
    spec = minimal()
    spec["transitions"][0]["action"] = {"tool": "count_items", "args": {"items": {"const": []}},
                                         "output_key": "result"}
    spec["output"]["ref"] = "result"
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault", lambda *args: "schema_drift")
    result = run_workflow(spec, {}, fault_config=FaultConfig(task_id="unsupported", rate=1))
    assert result.end_reason == "unsupported_fault_target" and not result.experiment_valid
    assert result.state == "start" and "result" not in result.belief and result.final_output is None
    assert result.faults_rejected and not result.faults_realised and result.recoverable is None
