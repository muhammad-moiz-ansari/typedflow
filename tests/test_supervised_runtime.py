"""Approval gates and CLI/demo acceptance through actual pinned Sherpa."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires pinned Sherpa optional dependency")
with patch("nltk.download", return_value=False):
    from typedflow.runtime.agent import run_workflow

from typedflow.cli import main
from typedflow.demo import DemoLLM, run_demo, scenario
from typedflow.interactive import console_approval, execute
from typedflow.inspection import load_records
from typedflow.repair.controller import RepairController
from typedflow.repair.budget import BudgetLimits


def perform(callback, **kwargs):
    task, spec, config = scenario()
    return execute(task, llm=DemoLLM(spec), supervised=True, approval_callback=callback,
                   fault_config=config, rep=config.rep, **kwargs)


def test_approved_patch_payload_is_validated_compiled_and_isolated():
    seen = []
    def approve(payload):
        seen.append(deepcopy(payload))
        assert payload["validation_report"]["valid"]
        assert payload["diff"] and payload["resume_state"]
        payload["candidate"]["transitions"] = []  # callback cannot mutate the installed candidate
        return True
    row = perform(approve)
    assert row["outcome"]["terminal"] == "success" and row["outcome"]["final_output"] == {"count": 4}
    assert len(seen) == 1 and len(row["spec_versions"]) == 2
    assert row["recovery_decisions"][0]["approval"] == "approved"
    assert row["spec_versions"][1]["spec"]["transitions"]
    assert row["cost"]["llm_calls"] == 2 and row["cost"]["recovery_tokens"] == 30
    assert row["cost"]["in_tokens"] == 40


@pytest.mark.parametrize("answer", [False, None, "yes", 1])
def test_rejected_patch_never_installs_or_continues(answer):
    row = perform(lambda payload: answer)
    assert row["outcome"] == {"terminal": "abstained", "final_output": None,
                              "end_reason": "approval_rejected", "runtime_failure": True}
    assert len(row["spec_versions"]) == 1
    assert not row["recovery_decisions"][0]["installed"]
    assert row["cost"]["tool_calls"] == 2 and row["cost"]["patch_ops"] == 0


@pytest.mark.parametrize("error", [EOFError(), KeyboardInterrupt(), RuntimeError("no approval service")])
def test_approval_failure_abstains(error):
    def broken(payload):
        raise error
    row = perform(broken)
    assert row["outcome"]["end_reason"] == "approval_error"
    assert row["outcome"]["final_output"] is None and len(row["spec_versions"]) == 1
    assert row["recovery_decisions"][0]["approval"] == "error"


def test_supervision_is_required_and_noninteractive_execution_never_prompts():
    task, spec, config = scenario()
    with pytest.raises(ValueError, match="callback"):
        execute(task, spec=spec, mode="fixed", supervised=True)
    row = execute(task, llm=DemoLLM(spec), supervised=False,
                  approval_callback=lambda p: pytest.fail("Unsupervised run prompted"),
                  fault_config=config, rep=config.rep)
    assert row["outcome"]["terminal"] == "success"
    assert all("approval" not in d for d in row["recovery_decisions"])


def test_invalid_candidate_never_reaches_approval(monkeypatch):
    original = DemoLLM.complete
    def bad(self, messages, purpose, rep=0):
        result = original(self, messages, purpose, rep)
        if purpose == "repair":
            result.text = result.text.replace("orders.order_list", "orders.missing")
        return result
    monkeypatch.setattr(DemoLLM, "complete", bad)
    row = perform(lambda payload: pytest.fail("Invalid candidate prompted"))
    assert row["outcome"]["terminal"] == "abstained" and len(row["spec_versions"]) == 1


def test_failed_native_compile_does_not_prompt(monkeypatch):
    import typedflow.runtime.agent as agent
    native = agent.compile_tfsm
    count = 0
    def fail_second(*args, **kwargs):
        nonlocal count
        count += 1
        if count == 2:
            raise ValueError("Cannot compile candidate")
        return native(*args, **kwargs)
    monkeypatch.setattr(agent, "compile_tfsm", fail_second)
    row = perform(lambda payload: pytest.fail("Uncompiled candidate prompted"))
    assert row["outcome"]["end_reason"] == "repair_rejected" and len(row["spec_versions"]) == 1


def test_fixed_fallback_is_gated_but_retry_is_not(monkeypatch):
    task, spec, _ = scenario()
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "unavailable" if tool == "get_customer" else None)
    policy = RepairController(mode="fixed", approval_callback=lambda p: False)
    row = run_workflow(spec, task["inputs"], task=task, recovery_controller=policy)
    assert row.terminal == "abstained" and row.end_reason == "approval_rejected"
    assert len(row.spec_versions) == 1
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "timeout" if tool == "get_customer" and k == 1 else None)
    policy = RepairController(mode="fixed", approval_callback=lambda p: pytest.fail("Retry prompted"))
    assert run_workflow(spec, task["inputs"], task=task, recovery_controller=policy).terminal == "success"


def test_replan_is_also_gated(monkeypatch):
    original = DemoLLM.complete
    def replan(self, messages, purpose, rep=0):
        result = original(self, messages, "repair" if purpose == "replan" else purpose, rep)
        if purpose == "repair":
            result.text = json.dumps({"decision": "replan", "reason": "Test a full replacement"})
        elif purpose == "replan":
            candidate = deepcopy(self.spec)
            candidate["transitions"][-1]["action"]["args"]["items"] = {"ref": "orders.order_list"}
            result.text = json.dumps(candidate)
        return result
    monkeypatch.setattr(DemoLLM, "complete", replan)
    row = perform(lambda payload: False, limits=BudgetLimits(2, 20, 40000))
    assert row["outcome"]["end_reason"] == "approval_rejected"
    assert row["recovery_decisions"][0]["decision"] == "replan"


@pytest.mark.parametrize("answer,expected", [("y", True), ("YES", True), ("n", False), ("", False), ("maybe", False)])
def test_console_explicit_yes_only(monkeypatch, capsys, answer, expected):
    monkeypatch.setattr("builtins.input", lambda prompt: answer)
    assert console_approval({"candidate": {}, "diff": [], "validation_report": {"valid": True}}) is expected
    assert "Validated recovery proposal" in capsys.readouterr().out


def test_cli_saved_spec_run_inspect_and_errors(tmp_path, capsys):
    task, spec, _ = scenario()
    task_path = tmp_path / "task.json"
    task_path.write_text(json.dumps(dict(task, expected={"value": "SECRET_ORACLE"})))
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec))
    output = tmp_path / "run.json"
    args = ["run", "--task", str(task_path), "--spec", str(spec_path), "--recovery", "fixed",
            "--supervised", "--out", str(output), "--show"]
    with patch("builtins.input", side_effect=AssertionError("Zero faults should not prompt")):
        assert main(args) == 0
    text = capsys.readouterr().out
    assert all(word in text for word in ("Validation", "stateDiagram-v2", "Live trace", "Final outcome"))
    assert "SECRET_ORACLE" not in output.read_text()
    row = load_records(output)[0]
    assert row["outcome"]["final_output"] == {"count": 4}
    assert main(["inspect", str(output), "--show"]) == 0
    assert main(args) == 2  # no overwrite
    assert main(["run", "--objective", "Something"]) == 2
    assert main(["run", "--task", str(task_path)]) == 2  # no implicit live provider
    spec_path.write_text(json.dumps({"spec_version": "tfsm/1"}))
    assert main(["run", "--task", str(task_path), "--spec", str(spec_path), "--recovery", "none"]) == 1
    task_path.write_text(json.dumps(dict(task, output_schema={"type": "nonsense"})))
    assert main(["run", "--task", str(task_path), "--spec", str(spec_path), "--recovery", "none"]) == 2
    task_path.write_text("[]")
    assert main(["run", "--task", str(task_path)]) == 2


def test_demo_procedure_saved_approval_and_rejection(tmp_path, capsys):
    output = tmp_path / "demo"
    manifest = run_demo(output)
    assert not manifest["live_inference"] and manifest["source_sha256"]
    approved, rejected = load_records(output / "approved.json")[0], load_records(output / "rejected.json")[0]
    assert approved["reference_check"]["passed"] and approved["faults_realised"][0]["class"] == "schema_drift"
    assert approved["spec_versions"][0]["spec"] != approved["spec_versions"][1]["spec"]
    assert rejected["outcome"]["end_reason"] == "approval_rejected"
    assert main(["inspect", str(output / "approved.json")]) == 0
    with pytest.raises(ValueError, match="fresh"):
        run_demo(output)


def test_cli_model_wiring_scoped_cache_and_offline_replay(tmp_path, monkeypatch, capsys):
    from typedflow.experiments.pilot import ManualFixtureTransport
    from typedflow.llm.ollama import OllamaAdapter
    task, spec, _ = scenario()
    config = subprocess.run(["git", "show", "origin/dev-raahim:configs/models.yaml"], capture_output=True)
    if config.returncode:
        pytest.skip("Canonical profiles require the local team ref")
    models = tmp_path / "models.yaml"
    models.write_bytes(config.stdout)
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec))
    online_calls = []
    def adapter(profile, **kwargs):
        transport = ManualFixtureTransport(profile, {task["objective"]: spec})
        def capture(path, payload):
            online_calls.append(path)
            return transport(path, payload)
        return OllamaAdapter(profile, transport=capture, **kwargs)
    monkeypatch.setattr("typedflow.llm.ollama.OllamaAdapter", adapter)
    common = ["run", "--objective", task["objective"], "--inputs", json.dumps(task["inputs"]),
              "--output-schema", json.dumps(task["output_schema"]), "--allowed-tools", *task["allowed_tools"],
              "--models", str(models), "--model", "qwen35", "--cache", str(tmp_path / "cache/db.sqlite")]
    first, replay = tmp_path / "first.json", tmp_path / "replay.json"
    assert main([*common, "--allow-live", "--out", str(first)]) == 0
    assert "/api/chat" in online_calls
    online_calls.clear()
    assert main([*common, "--out", str(replay)]) == 0
    assert not online_calls  # offline means no version/tags/chat calls either
    a, b = load_records(first)[0], load_records(replay)[0]
    assert a["outcome"] == b["outcome"]
    assert a["cost"]["in_tokens"] == b["cost"]["in_tokens"]
    assert b["llm_calls"][0]["cache_hit"] and b["cost"]["inference_in_tokens"] == 0
    assert main([*common, "--rep", "99"]) == 1  # cache miss, still no provider access
    assert not online_calls
    assert main(["run", "--objective", task["objective"], "--inputs", json.dumps(task["inputs"]),
                 "--allowed-tools", *task["allowed_tools"], "--output-schema", json.dumps(task["output_schema"]),
                 "--spec", str(spec_path), "--recovery", "none"]) == 0
