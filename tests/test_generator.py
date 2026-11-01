import json

from typedflow.catalog import load_domains
from typedflow.generator.examples import EXAMPLES
from typedflow.generator.format_repair import try_parse
from typedflow.generator.generator import Generator, build_prompt, is_abstention, sha256
from typedflow.generator.llm_protocol import LLMResult
from typedflow.validator import tfdag, tfsm

TOY = load_domains(("toy_weather",))
TASK = next(json.loads(l) for l in open("data/tasks/crm/dev.jsonl") if "refund_eligibility_01" in l)
GOOD = json.load(open("typedflow/baselines/manual/crm_refund_eligibility.json"))


class Stub:
    """Returns scripted responses in order; records (purpose, prompt)."""

    def __init__(self, *texts):
        self.texts, self.log = list(texts), []

    def complete(self, messages, purpose, rep=0):
        self.log.append((purpose, messages[0]["content"]))
        return LLMResult(self.texts.pop(0), 10, 5)


def test_few_shot_examples_are_valid():
    for rep, mod in (("tfsm", tfsm), ("tfdag", tfdag)):
        for task, spec in EXAMPLES[rep]:
            assert mod.validate(spec, task, catalog=TOY).valid, (rep, spec["spec_version"])


def test_prompt_contains_task_and_only_toy_examples():
    p = build_prompt(TASK, load_domains(), "tfsm")
    assert "get_refund_policy" in p and "compute_refund" in p  # task tools with schemas
    assert "get_city_coords" in p  # toy few-shots
    assert p.count("Return only JSON") == 1 and "{{" not in p


def test_try_parse():
    assert try_parse('{"a":1}') == ({"a": 1}, True)
    assert try_parse('```json\n{"a":1}\n```') == ({"a": 1}, True)
    assert try_parse("sure! {}")[1] is False


def test_valid_first_try():
    s = Stub(json.dumps(GOOD))
    r = Generator(s).generate(TASK)
    assert r.status == "ok" and r.parsed and not r.regenerated and len(r.calls) == 1


def test_format_repair_then_ok():
    s = Stub("oops not json", json.dumps(GOOD))
    r = Generator(s).generate(TASK)
    assert r.status == "ok" and [c.purpose for c in r.calls] == ["generate", "format_repair"]


def test_parse_failure_after_one_repair():
    r = Generator(Stub("bad", "still bad")).generate(TASK)
    assert r.status == "parse_failure" and not r.parsed and len(r.calls) == 2


def test_guided_regeneration_fixes():
    bad = json.loads(json.dumps(GOOD))
    bad["transitions"][0]["action"]["tool"] = "get_nothing"
    s = Stub(json.dumps(bad), json.dumps(GOOD))
    r = Generator(s).generate(TASK)
    assert r.status == "ok" and r.regenerated
    purpose, prompt = s.log[1]
    assert purpose == "regenerate" and "V040" in prompt and "get_nothing" in prompt


def test_regeneration_happens_at_most_once():
    bad = json.loads(json.dumps(GOOD))
    bad["transitions"][0]["action"]["tool"] = "get_nothing"
    s = Stub(json.dumps(bad), json.dumps(bad))
    r = Generator(s).generate(TASK)
    assert r.status == "invalid_plan" and len(s.log) == 2 and r.spec is None


def test_validation_disabled_never_regenerates():
    bad = json.loads(json.dumps(GOOD))
    bad["transitions"][0]["action"]["tool"] = "get_nothing"
    s = Stub(json.dumps(bad))
    r = Generator(s, validate=False).generate(TASK)
    assert r.status == "ok" and len(s.log) == 1 and r.spec == bad


def test_dag_generation_compiles():
    task = next(json.loads(l) for l in open("data/tasks/crm/dev.jsonl") if "order_count_01" in l)
    dag = {"spec_version": "tfdag/1", "inputs": {"email": {"type": "string"}}, "nodes": [
        {"id": "n1", "tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "deps": []},
        {"id": "n2", "tool": "list_orders", "args": {"customer_id": {"ref": "n1.customer_id"}}, "deps": ["n1"]},
        {"id": "n3", "tool": "count_items", "args": {"items": {"ref": "n2.orders"}}, "deps": ["n2"]}],
        "output": {"ref": "n3"}}
    r = Generator(Stub(json.dumps(dag)), representation="tfdag").generate(task)
    assert r.status == "ok" and tfsm.validate(r.tfsm_spec(), task).valid


def test_abstention_detected():
    assert is_abstention(EXAMPLES["tfsm"][1][1]) and not is_abstention(GOOD)
    assert sha256("x") == sha256("x")
