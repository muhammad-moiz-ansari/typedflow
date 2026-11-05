"""Matched-attempt diagnostic: identical first graph, one second attempt, no format repair."""
import json
from pathlib import Path
from types import SimpleNamespace

from typedflow.catalog import load_domains
from typedflow.experiments.conditions import Condition, conditions
from typedflow.experiments.gap1 import CLEAN_REPORT, UNPARSED, Gap1Pool
from typedflow.generator.llm_protocol import LLMResult
from typedflow.tasks.build_tasks import build_domains

ROOT = Path(__file__).resolve().parents[1]
PROFILE = {"model": "m", "digest": "d"}
TASK = next(t for t in build_domains(["crm"])["crm"] if t["split"] == "dev")
GOOD = json.loads((ROOT / f"typedflow/baselines/manual/crm_{TASK['template']}.json").read_text())
BAD = dict(GOOD, initial="nowhere")


class Scripted:
    def __init__(self, *texts):
        self.texts, self.prompts = list(texts), []

    def complete(self, messages, purpose, rep=0):
        self.prompts.append((purpose, messages[0]["content"]))
        return LLMResult(self.texts.pop(0), 10, 5, 1)


def plan(system, *texts):
    llm = Scripted(*texts)
    pool = Gap1Pool(llm, PROFILE, load_domains(("common", "crm")))
    cond = next(c for c in conditions("g1", "qwen35") if c.system == system)
    return pool.prepare(TASK, cond, 0), llm


def test_exactly_two_calls_and_identical_first_prompt():
    (u, lu), (v, lv) = plan("G1-U2", json.dumps(BAD), json.dumps(GOOD)), plan("G1-V2", json.dumps(BAD), json.dumps(GOOD))
    assert [p for p, _ in lu.prompts] == [p for p, _ in lv.prompts] == ["generate", "regenerate"]
    assert lu.prompts[0] == lv.prompts[0]
    assert u["status"] == v["status"] == "ok" and u["selected_attempt"] == v["selected_attempt"] == 1


def test_only_the_validator_arm_sees_issues():
    _, lu = plan("G1-U2", json.dumps(BAD), json.dumps(GOOD))
    _, lv = plan("G1-V2", json.dumps(BAD), json.dumps(GOOD))
    assert "static validator" not in lu.prompts[1][1]
    assert "rejected it with these issues" in lv.prompts[1][1]


def test_first_valid_candidate_wins_and_no_format_repair():
    p, llm = plan("G1-V2", json.dumps(GOOD), json.dumps(GOOD))
    assert p["selected_attempt"] == 0 and CLEAN_REPORT in llm.prompts[1][1]
    p, llm = plan("G1-V2", "not json at all", "also not json")
    assert p["status"] == "invalid_plan" and p["spec"] is None and UNPARSED in llm.prompts[1][1]
    assert [x for x, _ in llm.prompts] == ["generate", "regenerate"]


def test_condition_rules_and_ids_distinguish_arms():
    cs = conditions("g1", "qwen35")
    assert [c.system for c in cs] == ["B0", "G1-A", "G1-A-dag", "G1-B-dag", "E0", "G1-U2", "G1-V2"]
    assert len({c.condition_id(PROFILE, "stub") for c in cs}) == len(cs)
