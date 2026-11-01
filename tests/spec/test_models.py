import json
from pathlib import Path

from typedflow.spec.models import TFDAG, TFSM, schema_errors

SPEC = {
    "spec_version": "tfsm/1", "name": "refund", "inputs": {"email": {"type": "string"}},
    "initial": "start",
    "states": [{"name": "start"}, {"name": "have", "description": "x"}, {"name": "done", "terminal": "success"}],
    "transitions": [
        {"id": "t1", "trigger": "a", "source": "start", "dest": "have",
         "action": {"tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "output_key": "customer"}},
        {"id": "t2", "trigger": "b", "source": "have", "dest": "done",
         "guard": {"all": [{"ref": "customer.tier", "op": "==", "value": {"const": "gold"}},
                           {"not": {"ref": "customer.x", "op": "not_exists"}}]},
         "action": {"tool": "t", "args": {"k": {"const": 1}}, "output_key": "result"}},
    ],
    "output": {"ref": "result"},
    "limits": {"max_visits_per_state": 3, "max_steps": 30},
}
DAG = {
    "spec_version": "tfdag/1", "inputs": {"email": {"type": "string"}},
    "nodes": [{"id": "n1", "tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "deps": []}],
    "output": {"ref": "n1.customer_id"},
}


def test_tfsm_valid():
    assert schema_errors(SPEC, "tfsm") == []
    TFSM.model_validate(SPEC)


def test_tfdag_valid():
    assert schema_errors(DAG, "tfdag") == []
    TFDAG.model_validate(DAG)


def test_tfsm_bad_version_and_arg():
    bad = json.loads(json.dumps(SPEC))
    bad["spec_version"] = "tfsm/2"
    bad["transitions"][0]["action"]["args"]["email"] = "raw string"
    assert len(schema_errors(bad, "tfsm")) >= 2


def test_baseline_phase1_unaffected():
    assert Path("typedflow-baseline/results/live_gemini_35.json").exists()
