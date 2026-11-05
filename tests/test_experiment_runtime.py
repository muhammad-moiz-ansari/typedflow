"""Moiz system adapters with a stub provider, real Sherpa and the team oracle."""

from copy import deepcopy
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires pinned Sherpa optional dependency")
with patch("nltk.download", return_value=False):
    from typedflow.experiments.moiz import MoizSystems

from typedflow.catalog import load_domains
from typedflow.experiments.conditions import Condition, conditions, validate_record
from typedflow.experiments.pilot import write_dev_pilot
from typedflow.generator.llm_protocol import LLMResult
from typedflow.repair.controller import RepairController

ROOT = Path(__file__).resolve().parents[1]
TASK = json.loads(Path("data/tasks/crm/dev.jsonl").read_text().splitlines()[0])
GOOD = json.loads(Path("typedflow/baselines/manual/crm_order_count.json").read_text())
PROFILE = {"provider": "ollama", "model": "unit-fixture", "digest": "a" * 64, "seed_base": 4015,
           "num_ctx": 8192, "temperature": 0, "thinking": False, "max_output_tokens": 1500}
PROVENANCE = {"git_sha": "unit-test-base", "sherpa_sha": "unit-test-pin", "source_sha256": "unit-test-code"}


@pytest.fixture(scope="module")
def oracle(tmp_path_factory):
    try:
        source = subprocess.check_output(["git", "show", "origin/dev-raahim:typedflow/eval/oracle.py"], cwd=ROOT)
    except subprocess.CalledProcessError:
        pytest.skip("Requires local team oracle ref; no fetch attempted")
    path = tmp_path_factory.mktemp("team-oracle") / "oracle.py"
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("moiz_test_team_oracle", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.evaluate


class Stub:
    def __init__(self, *outputs):
        self.outputs, self.requests = list(outputs), []

    def complete(self, messages, purpose, rep=0):
        self.requests.append((deepcopy(messages), purpose, rep))
        output = self.outputs.pop(0) if self.outputs else GOOD
        if isinstance(output, Exception):
            raise output
        if hasattr(output, "text"):
            return output
        return LLMResult(json.dumps(output), 10, 4, 1)


def adapter(oracle, stub=None):
    return MoizSystems(stub or Stub(), PROFILE, "qwen35", load_domains(), oracle, PROVENANCE,
                       evidence_kind="unit_test", controller_factory=lambda llm, **kw: RepairController(
                           llm, estimator=lambda messages: 1, output_tokens=1, **kw))


def test_initial_plan_shared_across_systems_rates_caps_and_history(oracle):
    stub = Stub()
    systems = adapter(oracle, stub)
    selected = [c for c in conditions("g2", "qwen35", rates=[0]) if c.system != "B0"]
    selected += [replace(c, fault_rate=0) for c in conditions("g3", "qwen35")]
    selected += [replace(conditions("abl", "qwen35")[1], fault_rate=0)]
    rows = [systems.run_condition(TASK, condition) for condition in selected]
    assert len(stub.requests) == 1 and len({row["initial_plan_id"] for row in rows}) == 1
    assert all(row["outcome"]["oracle_pass"] for row in rows)
    assert rows[0]["cost"]["inference_in_tokens"] == 10
    assert all(row["cost"]["inference_in_tokens"] == 0 for row in rows[1:])
    assert all(row["cost"]["in_tokens"] == 10 for row in rows)
    assert len({row["run_id"] for row in rows}) == len(rows)
    for row in rows:
        validate_record(row)
        assert all(event["ts"] and event["elapsed_ms"] >= 0 for event in row["trace"])
        assert row["spec_versions"][0]["created_by"] == "generate"


def test_repetitions_and_profile_changes_do_not_collapse(oracle):
    stub = Stub()
    systems = adapter(oracle, stub)
    condition = Condition("g2", "TF", "qwen35", 0)
    zero = systems.run_condition(TASK, condition, rep=0)
    one = systems.run_condition(TASK, condition, rep=1)
    assert len(stub.requests) == 2 and zero["initial_plan_id"] != one["initial_plan_id"]
    assert (zero["decoding_seed"], one["decoding_seed"]) == (4015, 4016)
    assert zero["run_id"] != one["run_id"]
    changed_source = MoizSystems(Stub(), PROFILE, "qwen35", load_domains(), oracle,
                                 dict(PROVENANCE, source_sha256="another-version"), evidence_kind="unit_test")
    assert changed_source.condition_id(condition) != systems.condition_id(condition)
    with pytest.raises(ValueError):
        systems.run_condition(TASK, replace(condition, model="qwen3"))


def test_oracle_targets_never_enter_generation_and_are_not_cached_outcomes(oracle):
    stub = Stub()
    systems = adapter(oracle, stub)
    condition = Condition("g2", "TF", "qwen35", 0)
    first = systems.run_condition(TASK, condition)
    changed = deepcopy(TASK)
    changed["expected"]["value"] = {"count": "ORACLE_SENTINEL_DO_NOT_SEND"}
    second = systems.run_condition(changed, condition)
    assert len(stub.requests) == 1 and "ORACLE_SENTINEL_DO_NOT_SEND" not in json.dumps(stub.requests)
    assert first["outcome"]["oracle_pass"] and not second["outcome"]["oracle_pass"]
    assert first["initial_plan_id"] == second["initial_plan_id"] and first["run_id"] != second["run_id"]


def test_static_ablation_executes_shared_first_candidate_with_runtime_checks(oracle):
    bad = deepcopy(GOOD)
    bad["transitions"][0]["action"]["tool"] = "unknown_tool"
    stub = Stub(bad, GOOD)
    systems = adapter(oracle, stub)
    validated = systems.run_condition(TASK, Condition("g2", "TF", "qwen35", 0))
    unvalidated = systems.run_condition(TASK, replace(conditions("abl", "qwen35")[0], fault_rate=0))
    assert validated["generation"]["regenerated"] and validated["outcome"]["oracle_pass"]
    assert not unvalidated["generation"]["regenerated"] and not unvalidated["generation"]["contract_valid"]
    assert unvalidated["outcome"]["executed"] and not unvalidated["outcome"]["oracle_pass"]
    assert unvalidated["failures"][0]["class"] == "tool_unavailable"
    assert validated["first_attempt_id"] == unvalidated["first_attempt_id"]
    assert [purpose for _, purpose, _ in stub.requests] == ["generate", "regenerate"]


def test_schema_invalid_unvalidated_plan_is_still_rejected_by_runtime(oracle):
    systems = adapter(oracle, Stub({}))
    row = systems.run_condition(TASK, replace(conditions("abl", "qwen35")[0], fault_rate=0))
    assert not row["generation"]["parse_valid"] and row["outcome"]["runtime_failure"]
    assert row["cost"]["tool_calls"] == 0


def test_repair_usage_versions_and_prompts_join_initial_generation(oracle, monkeypatch):
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "schema_drift" if tool == "list_orders" and k == 1 else None)
    proposal = {"decision": "patch", "reason": "Use live field", "patch": [
        {"op": "replace_arg", "transition_id": GOOD["transitions"][-1]["id"], "arg": "items", "value": {"ref": "orders.order_list"}}]}
    row = adapter(oracle, Stub(GOOD, proposal)).run_condition(TASK, Condition("g2", "TF", "qwen35", .25))
    validate_record(row)
    assert row["outcome"]["oracle_pass"] and row["recoverable"] is True
    assert [c["purpose"] for c in row["llm_calls"]] == ["generate", "repair"]
    assert row["cost"]["in_tokens"] == 20 and row["cost"]["out_tokens"] == 8
    assert row["cost"]["recovery_tokens"] == 14 and row["cost"]["repair_calls"] == 1
    assert len(row["spec_versions"]) == 2 and row["spec_versions"][1]["created_by"] == "patch"
    assert row["prompt_sha256"]["repair"] and row["spec_versions"][1]["diff_from_prev"]
    assert [f["k"] for f in row["faults_realised"]] == [1, 2]


@pytest.mark.parametrize("mode", ["provider_error", "missing_usage", "invalid_plan"])
def test_generation_failure_and_missing_usage_have_explicit_records(oracle, mode):
    if mode == "provider_error":
        stub = Stub(RuntimeError("offline miss"))
    elif mode == "missing_usage":
        stub = Stub(SimpleNamespace(text=json.dumps(GOOD), in_tokens=0, out_tokens=0, latency_ms=0,
                                    usage=SimpleNamespace(in_tokens=None, out_tokens=None)))
    else:
        bad = deepcopy(GOOD)
        bad["transitions"][0]["action"]["tool"] = "not_registered"
        stub = Stub(bad, bad)
    row = adapter(oracle, stub).run_condition(TASK, Condition("g2", "TF", "qwen35", 0))
    validate_record(row)
    if mode == "invalid_plan":
        assert row["generation"]["status"] == "invalid_plan" and not row["outcome"]["executed"]
        assert row["experiment_valid"]  # measured plan failure remains in the denominator
    else:
        assert not row["experiment_valid"] and not row["cost"]["usage_complete"]


def test_invalid_targets_block_reporting_without_silently_dropping_rows(oracle, monkeypatch, tmp_path):
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "schema_drift" if tool == "count_items" else None)
    report = []
    manifest = write_dev_pilot(adapter(oracle), [TASK], [Condition("g2", "TF", "qwen35", .25)],
                               tmp_path / "invalid", lambda *args: report.append(args))
    assert manifest["status"] == "reporting_blocked" and manifest["invalid_runs"] == 1 and not report
    rows = (tmp_path / "invalid/runs.jsonl").read_text().splitlines()
    assert len(rows) == 1 and json.loads(rows[0])["faults_rejected"]


def test_dev_only_fresh_outputs_and_record_tampering_guards(oracle, tmp_path):
    systems = adapter(oracle)
    condition = Condition("g2", "TF", "qwen35", 0)
    for tasks, selected in [([dict(TASK, split="test")], [condition]), ([TASK], [condition, condition])]:
        with pytest.raises(ValueError):
            write_dev_pilot(systems, tasks, selected, tmp_path / "no-output", lambda *a: None)
    assert not (tmp_path / "no-output").exists()
    out = tmp_path / "pilot"
    write_dev_pilot(systems, [TASK], [condition], out, lambda *args: None)
    original = (out / "runs.jsonl").read_bytes()
    with pytest.raises(FileExistsError):
        write_dev_pilot(systems, [TASK], [condition], out, lambda *args: None)
    assert (out / "runs.jsonl").read_bytes() == original
    row = json.loads(original)
    for change in ("budget", "profile", "prompt", "run"):
        altered = deepcopy(row)
        if change == "budget":
            altered["cost"]["limits"]["tool_calls"] = 999
        elif change == "profile":
            altered["model_profile"]["num_ctx"] = 1
        elif change == "prompt":
            altered["llm_calls"][0]["messages"][0]["content"] = "changed"
        else:
            altered["run_id"] = "changed"
        with pytest.raises(ValueError):
            validate_record(altered)
