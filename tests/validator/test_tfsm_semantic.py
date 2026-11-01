import copy
import json
from pathlib import Path

import pytest

from typedflow.validator.tfsm import validate

BASE = json.loads(Path("typedflow/baselines/manual/crm_refund_eligibility.json").read_text())
TASK = next(json.loads(l) for l in open("data/tasks/crm/dev.jsonl")
            if '"crm_refund_eligibility_01"' in l)


def mut(fn, task_fn=None):
    s, t = copy.deepcopy(BASE), copy.deepcopy(TASK)
    fn(s)
    if task_fn:
        task_fn(t)
    return validate(s, t)


def tr(s, i):
    return s["transitions"][i]


CASES = {
    "V040": lambda s: tr(s, 0)["action"].__setitem__("tool", "no_such_tool"),
    "V042": lambda s: tr(s, 0)["action"]["args"].clear(),
    "V043": lambda s: tr(s, 0)["action"]["args"].__setitem__("zzz", {"const": 1}),
    "V044": lambda s: tr(s, 2)["action"]["args"].__setitem__("tier", {"const": 5}),
    "V045": lambda s: tr(s, 1)["action"]["args"].__setitem__("order_id", {"ref": "input.nope"}),
    "V046": lambda s: tr(s, 1)["action"]["args"].__setitem__("order_id", {"ref": "policy.tier"}),
    "V047": lambda s: tr(s, 2)["action"]["args"].__setitem__("tier", {"ref": "customer.missing"}),
    "V048": lambda s: tr(s, 2)["action"]["args"].__setitem__("tier", {"ref": "order.total"}),
    "V050": lambda s: tr(s, 3).__setitem__("guard", {"ref": "customer.tier", "op": "<", "value": {"const": 3}}),
    "V060": lambda s: s.__setitem__("output", {"ref": "policy"}),
    "V070": lambda s: s["limits"].__setitem__("max_steps", 999),
}


def test_base_valid():
    r = validate(BASE, TASK)
    assert r.valid, r.errors


@pytest.mark.parametrize("code", sorted(CASES))
def test_fail(code):
    r = mut(CASES[code])
    assert code in r.codes, (code, [i.render() for i in r.errors])


def test_v041_not_allowed():
    r = mut(lambda s: None, lambda t: t["allowed_tools"].remove("compute_refund"))
    assert "V041" in r.codes


def test_v046_branch_only_assignment():
    # 'result' is assigned on both branches -> OK; use a key assigned on one branch only.
    def f(s):  # assigned on every path but wrong type for the task output
        s["output"] = {"ref": "customer"}
    r = mut(f)
    assert r.codes == {"V060"} and "incompatible" in r.errors[0].message

    def g(s):  # make t5 not produce 'result' -> output unassigned on the not_eligible path
        del tr(s, 4)["action"]
    assert "V060" in mut(g).codes


def test_multiple_producers_must_all_be_compatible():
    # compute_refund and make_ineligible_result both write 'result' with a compatible schema.
    assert validate(BASE, TASK).valid


def test_abstention_spec_valid():
    spec = {"spec_version": "tfsm/1", "inputs": {"email": {"type": "string"}}, "initial": "start",
            "states": [{"name": "start"}, {"name": "abstain", "terminal": "abstained"}],
            "transitions": [{"id": "t1", "trigger": "give_up", "source": "start", "dest": "abstain"}],
            "output": {"ref": "result"}}
    assert validate(spec, TASK).valid


def test_drifted_revision_breaks_refs():
    r = validate(BASE, TASK, catalog_revision=2)
    assert not r.valid  # revision 2 renames fields used by the manual SM
