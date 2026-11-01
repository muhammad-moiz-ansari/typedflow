import copy
import json

from typedflow.compiler.dag_to_tfsm import dag_to_tfsm
from typedflow.validator import tfdag, tfsm
from tests.helpers.mini_exec import run
from typedflow.catalog import load_domains

TASK = next(json.loads(l) for l in open("data/tasks/crm/dev.jsonl") if '"crm_order_count_01"' in l)
DAG = {"spec_version": "tfdag/1", "inputs": {"email": {"type": "string"}},
       "nodes": [
           {"id": "n2", "tool": "list_orders", "args": {"customer_id": {"ref": "n1.customer_id"}}, "deps": ["n1"]},
           {"id": "n1", "tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "deps": []},
           {"id": "n3", "tool": "count_items", "args": {"items": {"ref": "n2.orders"}}, "deps": ["n2"]}],
       "output": {"ref": "n3"}}


def v(mutate=None):
    d = copy.deepcopy(DAG)
    if mutate:
        mutate(d)
    return tfdag.validate(d, TASK)


def test_valid():
    assert v().valid, v().errors


def test_failures():
    assert "V001" in v(lambda d: d.__setitem__("spec_version", "x")).codes
    assert "V010" in v(lambda d: d["nodes"].append(copy.deepcopy(d["nodes"][0]))).codes
    assert "V012" in v(lambda d: d["nodes"][0].__setitem__("deps", ["zz"])).codes
    assert "V032" in v(lambda d: d["nodes"][1].__setitem__("deps", ["n3"])).codes
    assert "V040" in v(lambda d: d["nodes"][1].__setitem__("tool", "nope")).codes
    assert "V041" in v(lambda d: d["nodes"][1].__setitem__("tool", "get_order")).codes
    assert "V042" in v(lambda d: d["nodes"][1]["args"].clear()).codes
    assert "V043" in v(lambda d: d["nodes"][1]["args"].__setitem__("q", {"const": 1})).codes
    assert "V044" in v(lambda d: d["nodes"][1]["args"].__setitem__("email", {"const": 3})).codes
    assert "V047" in v(lambda d: d["nodes"][2]["args"].__setitem__("items", {"ref": "n2.nope"})).codes
    assert "V048" in v(lambda d: d["nodes"][0]["args"].__setitem__("customer_id", {"ref": "n1"})).codes
    assert "V060" in v(lambda d: d.__setitem__("output", {"ref": "n1"})).codes


def test_ref_must_be_transitive_dependency():
    r = v(lambda d: d["nodes"][0].__setitem__("deps", []))
    assert "V046" in r.codes


def test_dag_to_tfsm_stable_and_executable():
    spec = dag_to_tfsm(DAG)
    assert [t["id"] for t in spec["transitions"]] == ["t_n1", "t_n2", "t_n3"]
    assert dag_to_tfsm(DAG) == spec
    assert tfsm.validate(spec, TASK).valid
    kind, out = run(spec, TASK["inputs"], load_domains())
    assert kind == "success" and out == TASK["expected"]["value"]


def test_topo_tiebreak_by_id():
    d = copy.deepcopy(DAG)
    d["nodes"] = [{"id": "b", "tool": "get_customer", "args": {}, "deps": []},
                  {"id": "a", "tool": "get_customer", "args": {}, "deps": []}]
    assert [t["id"] for t in dag_to_tfsm(d)["transitions"]] == ["t_a", "t_b"]
