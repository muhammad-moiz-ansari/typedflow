"""Stub-controller recovery through the real pinned Sherpa runtime."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires pinned Sherpa optional dependency")
with patch("nltk.download", return_value=False):
    from typedflow.runtime.agent import TypedFlowAgent, run_workflow

from typedflow.catalog import load_domains
from typedflow.catalog.registry import Catalog
from typedflow.generator.llm_protocol import LLMResult
from typedflow.repair.budget import BudgetLimits
from typedflow.repair.controller import RepairController
from typedflow.runtime.faults import FaultConfig

DEV = [json.loads(line) for line in Path("data/tasks/crm/dev.jsonl").read_text().splitlines()]


class Stub:
    def __init__(self, *outputs, incoming=20, outgoing=10):
        self.outputs, self.incoming, self.outgoing = list(outputs), incoming, outgoing
        self.requests = []

    def complete(self, messages, purpose, rep=0):
        self.requests.append((deepcopy(messages), purpose, rep))
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        if hasattr(output, "text"):
            return output
        return LLMResult(json.dumps(output), self.incoming, self.outgoing, 12)


def manual(task):
    return json.loads(Path(f"typedflow/baselines/manual/crm_{task['template']}.json").read_text())


def repair(spec):
    transition = next(t for t in spec["transitions"] if t.get("action", {}).get("tool") == "count_items")
    return {"decision": "patch", "reason": "Use the live order-list field", "patch": [
        {"op": "replace_arg", "transition_id": transition["id"], "arg": "items", "value": {"ref": "orders.order_list"}}]}


def controller(stub=None, mode="model", **kwargs):
    # Deterministic small preflight estimate isolates budget tests from tokenizer
    # assumptions. Actual usage is still counted from each stub result.
    return RepairController(stub, mode=mode, estimator=lambda messages: 1, output_tokens=1, **kwargs)


def inject(monkeypatch, tool="list_orders", kind="schema_drift", always=False):
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, name, k: kind if name == tool and (always or k == 1) else None)


def run(task, policy, *, spec=None, limits=None, catalog=None):
    return run_workflow(spec or manual(task), task["inputs"], task=task, catalog=catalog,
                        fault_config=FaultConfig(task_id=task["task_id"], rate=0.25, rep=1),
                        recovery_controller=policy, budget_limits=limits)


def test_live_drift_patch_resume_preserves_prefix_and_fault_state(monkeypatch, tmp_path):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    llm = Stub(repair(spec))
    task = dict(task, expected={"value": "ORACLE_SENTINEL_NEVER_SEND"})
    result = run(task, controller(llm))
    assert result.terminal == "success" and result.final_output == {"count": 4}, result.to_dict()
    assert not result.runtime_failure and len(result.spec_versions) == 2
    assert result.spec_versions[0]["spec"] == spec and result.spec_versions[1]["created_by"] == "patch"
    assert result.spec_versions[1]["validation_report"]["valid"]
    assert result.spec_versions[1]["diff_from_prev"]
    assert [call["tool"] for call in result.tool_call_records].count("get_customer") == 1
    assert [e["k"] for e in result.faults_realised] == [1, 2]
    assert result.faults_realised[1]["trigger_k"] == 1
    assert result.cost["repair_calls"] == 1 and result.cost["recovery_tokens"] == 30
    assert result.cost["recomputed_transitions"] == 0
    assert "ORACLE_SENTINEL_NEVER_SEND" not in json.dumps(llm.requests)
    assert llm.requests[0][1:] == ("repair", 1)
    (tmp_path / "stubbed-drift-recovery.json").write_text(json.dumps({
        "evidence_type": "scripted_fault_and_stub_controller_acceptance", "result": result.to_dict()}, indent=2), encoding="utf-8")


def test_validation_guided_second_proposal_and_rejected_candidates(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    bad = repair(spec)
    bad["patch"][0]["value"] = {"ref": "orders.nonexistent"}
    llm = Stub(bad, repair(spec))
    result = run(task, controller(llm))
    assert result.terminal == "success" and result.cost["repair_calls"] == 2
    assert result.cost["recovery_tokens"] == 60
    assert "validation_errors" in json.loads(llm.requests[1][0][-1]["content"])
    assert any(not d["installed"] and d.get("validation_report", {}).get("valid") is False for d in result.recovery_decisions)
    assert len(result.spec_versions) == 2
    twice_bad = run(task, controller(Stub(bad, bad)))
    assert twice_bad.terminal == "abstained" and twice_bad.final_output is None
    assert len(twice_bad.spec_versions) == 1 and twice_bad.spec_versions[0]["spec"] == spec
    assert twice_bad.cost["repair_calls"] == 2 and twice_bad.state == spec["transitions"][1]["source"]


def test_wrong_patch_field_gets_compact_feedback_and_real_budget_retry(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    bad = repair(spec)
    bad["patch_operations"] = bad.pop("patch")
    llm = Stub(bad, repair(spec))
    # Use the production estimator and an explicit 512-token output reserve.
    # The old full-schema dump exhausted even this small-response allowance.
    # Canonical 1,500-token responses may still leave no room for two attempts.
    result = run(task, RepairController(llm, output_tokens=512), limits=BudgetLimits(2, 20, 4000))
    assert result.terminal == "success", result.to_dict()
    assert result.cost["repair_calls"] == 2
    feedback = json.loads(llm.requests[1][0][-1]["content"])["validation_errors"]
    assert len(feedback) == 1 and len(feedback[0]) <= 1200
    assert "patch_operations" in feedback[0] and "Failed validating" not in feedback[0]
    assert result.recovery_decisions[0]["decision"] == "invalid_proposal"
    assert not result.recovery_decisions[0]["installed"]
    assert '"patch", a nonempty array' in llm.requests[0][0][0]["content"]


@pytest.mark.parametrize("kind", ["timeout", "malformed_output"])
def test_deterministic_retry_uses_no_model(monkeypatch, kind):
    task = DEV[0]
    inject(monkeypatch, "get_customer", kind)
    llm = Stub()
    result = run(task, controller(llm, mode="fixed"))
    assert result.terminal == "success" and result.final_output == task["expected"]["value"]
    assert not llm.requests and result.cost["repair_calls"] == 0 and result.tool_calls == 4
    assert any(d["decision"] == "retry" and d["installed"] for d in result.recovery_decisions)


@pytest.mark.parametrize("kind", ["unavailable", "persistent_error"])
def test_declared_fallback_is_validated_and_does_not_reset_faults(monkeypatch, kind):
    task = DEV[0]
    inject(monkeypatch, "get_customer", kind)
    llm = Stub()
    result = run(task, controller(llm, mode="fixed"))
    assert result.terminal == "success" and result.final_output == task["expected"]["value"]
    assert not llm.requests and result.spec_versions[-1]["created_by"] == "fallback"
    assert result.spec_versions[-1]["spec"]["transitions"][0]["action"]["tool"] == "lookup_customer_backup"
    assert result.faults_realised[0]["persistent"] and result.tool_calls == 4


def test_fixed_fallback_without_alternate_fails(monkeypatch):
    inject(monkeypatch, "count_items", "unavailable")
    result = run(DEV[0], controller(Stub(), mode="fixed"))
    assert result.terminal == "failed" and result.end_reason == "no_fallback"
    assert result.recoverable is False and result.cost["repair_calls"] == 0


def test_replan_starts_with_inputs_and_retains_counts_and_usage(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    from typedflow.repair.patch import apply_patch
    candidate = apply_patch(spec, repair(spec)["patch"])
    llm = Stub({"decision": "replan", "reason": "Build a fresh live-contract plan"}, candidate)
    result = run(task, controller(llm))
    assert result.terminal == "success", result.to_dict()
    assert [r[1] for r in llm.requests] == ["repair", "replan"]
    assert result.cost["repair_calls"] == 2 and result.cost["recovery_tokens"] == 60
    assert [c["tool"] for c in result.tool_call_records].count("get_customer") == 2
    assert result.cost["recomputed_transitions"] == 1
    assert next(e for e in result.trace if e.get("decision") == "replan")["invalidated"]
    assert [e["k"] for e in result.faults_realised] == [1, 2]


def test_patch_earlier_executed_step_invalidates_and_recomputes(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    proposal = repair(spec)
    proposal["patch"].append({"op": "replace_arg", "transition_id": spec["transitions"][0]["id"],
                              "arg": "email", "value": {"const": task["inputs"]["email"]}})
    result = run(task, controller(Stub(proposal)))
    assert result.terminal == "success" and result.final_output == task["expected"]["value"]
    event = next(e for e in result.trace if e.get("decision") == "patch")
    assert event["state"] == "start" and "customer" in event["invalidated"]
    assert result.cost["recomputed_transitions"] == 1


@pytest.mark.parametrize("cap", [0, 1])
def test_model_call_caps_abstain_without_extra_calls(monkeypatch, cap):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    bad = repair(spec)
    bad["patch"][0]["transition_id"] = "missing"
    llm = Stub(bad, repair(spec))
    result = run(task, controller(llm), limits=BudgetLimits(cap, 20, 4000))
    assert result.terminal == "abstained" and result.end_reason == "budget_exhausted"
    assert len(llm.requests) == result.cost["repair_calls"] == cap
    assert len(result.spec_versions) == 1


def test_cap_zero_still_allows_fixed_recovery(monkeypatch):
    inject(monkeypatch, "get_customer", "timeout")
    result = run(DEV[0], controller(Stub(), mode="fixed"), limits=BudgetLimits(0, 20, 4000))
    assert result.terminal == "success" and result.cost["repair_calls"] == 0


def test_tool_cap_is_checked_before_invocation_and_recovery(monkeypatch):
    inject(monkeypatch)
    llm = Stub(repair(manual(DEV[0])))
    result = run(DEV[0], controller(llm), limits=BudgetLimits(2, 1, 4000))
    assert result.terminal == "abstained" and result.end_reason == "budget_exhausted"
    assert result.tool_calls == 1 and not llm.requests and not result.faults_realised


def test_token_preflight_and_actual_overrun_are_both_enforced(monkeypatch):
    task = DEV[0]
    inject(monkeypatch)
    proposal = repair(manual(task))
    llm = Stub(proposal, incoming=12, outgoing=15)
    blocked = run(task, RepairController(llm, estimator=lambda m: 100, output_tokens=1), limits=BudgetLimits(2, 20, 10))
    assert blocked.end_reason == "budget_exhausted" and not llm.requests
    exceeded = run(task, controller(llm), limits=BudgetLimits(2, 20, 10))
    assert exceeded.end_reason == "budget_exhausted" and exceeded.cost["recovery_tokens"] == 27
    assert exceeded.cost["repair_calls"] == 1 and len(exceeded.spec_versions) == 1


def test_missing_usage_and_provider_exception_never_bypass_caps(monkeypatch):
    task = DEV[0]
    inject(monkeypatch)
    proposal = repair(manual(task))
    response = SimpleNamespace(text=json.dumps(proposal), usage=SimpleNamespace(in_tokens=None, out_tokens=None))
    for output in (response, RuntimeError("offline provider error")):
        llm = Stub(output, proposal)
        result = run(task, controller(llm))
        assert result.terminal == "abstained" and result.end_reason == "budget_exhausted"
        assert result.cost["repair_calls"] == 1 and not result.cost["usage_known"]
        assert result.recovery_calls[0]["in_tokens"] is None and len(llm.requests) == 1


def test_repeated_faults_cannot_reset_transition_limits(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    spec["limits"]["max_steps"] = 2
    inject(monkeypatch, "get_customer", "timeout", always=True)
    result = run(task, controller(Stub(), mode="fixed"), spec=spec)
    assert result.terminal == "abstained" and result.end_reason == "step_limit"
    assert result.tool_calls == 2 and len(result.spec_versions) == 1


def test_explicit_abstain_and_history_ablation(monkeypatch):
    inject(monkeypatch)
    llm = Stub({"decision": "abstain", "reason": "Cannot recover"})
    result = run(DEV[0], controller(llm, include_history=False))
    assert result.terminal == "abstained" and result.final_output is None
    context = json.loads(llm.requests[0][0][-1]["content"])
    assert "history" not in context and "failure" in context and "neighborhood" in context
    assert result.cost["repair_calls"] == 1


def test_real_idempotent_write_retry_has_exact_expected_side_effects(monkeypatch):
    task = DEV[-1]
    inject(monkeypatch, "create_ticket", "malformed_output")
    result = run(task, controller(Stub(), mode="fixed"))
    assert result.terminal == "success" and result.final_output == task["expected"]["value"], result.to_dict()
    assert list(result.final_store["tickets"].values()) == task["expected_side_effects"]
    assert result.failures[0].store_changed and result.cost["repair_calls"] == 0
    assert [c["tool"] for c in result.tool_call_records].count("create_ticket") == 2


def test_untrusted_write_is_not_replayed_after_invalid_output(monkeypatch):
    task = DEV[-1]
    original = load_domains()
    invoked = []
    tool = original.get("create_ticket")
    def wrapped(**kwargs):
        invoked.append(kwargs)
        return tool.fn(**kwargs)
    catalog = Catalog(dict(original.registry, create_ticket=replace(tool, fn=wrapped)))
    inject(monkeypatch, "create_ticket", "malformed_output")
    result = run(task, controller(Stub(), mode="fixed"), catalog=catalog)
    assert result.terminal == "abstained" and result.end_reason == "unsafe_replay"
    assert len(invoked) == 1 and list(result.final_store["tickets"].values()) == task["expected_side_effects"]


def test_controller_reuse_keeps_sessions_independent(monkeypatch):
    task = DEV[0]
    inject(monkeypatch)
    llm = Stub(repair(manual(task)), repair(manual(task)))
    policy = controller(llm)
    agent = TypedFlowAgent(spec=manual(task), inputs=task["inputs"], task=task,
                          fault_config=FaultConfig(task_id=task["task_id"], rate=0.25), recovery_controller=policy)
    first = agent.run()
    session = agent.recovery_session
    second = agent.run()
    one, two = first.to_dict(), second.to_dict()
    assert one["cost"].pop("wall_ms") >= 0 and two["cost"].pop("wall_ms") >= 0
    assert one == two and session is not agent.recovery_session


@pytest.mark.parametrize("task", DEV, ids=lambda t: t["task_id"])
def test_recovery_enabled_zero_fault_workflows_stay_unchanged(task):
    llm = Stub()
    result = run_workflow(manual(task), task["inputs"], task=task, recovery_controller=controller(llm))
    assert result.terminal == "success" and result.final_output == task["expected"]["value"]
    assert list(result.final_store["tickets"].values()) == task["expected_side_effects"]
    assert not llm.requests and result.cost["repair_calls"] == 0


@pytest.mark.parametrize("decision", ["patch", "replan"])
def test_written_action_cannot_be_changed_or_replanned(decision):
    task = DEV[-1]
    spec = manual(task)
    # Leave execution unvalidated initially to exercise a failure after a real
    # write. Recovery candidates still require full live-contract validation.
    target = next(t for t in spec["transitions"] if t["trigger"] == "list_basic")
    target["guard"] = {"ref": "missing", "op": "==", "value": {"const": 1}}
    proposal = {"decision": "replan", "reason": "Try to restart after a write"}
    if decision == "patch":
        write = next(t for t in spec["transitions"] if t.get("action", {}).get("tool") == "create_ticket")
        proposal = {"decision": "patch", "reason": "Change already-written args", "patch": [
            {"op": "set_guard", "transition_id": target["id"], "guard": None},
            {"op": "replace_arg", "transition_id": write["id"], "arg": "category", "value": {"const": "other"}}]}
    llm = Stub(proposal)
    result = run_workflow(spec, task["inputs"], task=task, recovery_controller=controller(llm))
    assert result.terminal == "abstained" and result.end_reason == "unsafe_replay", result.to_dict()
    assert len(result.spec_versions) == 1 and len(llm.requests) == 1
    assert list(result.final_store["tickets"].values()) == task["expected_side_effects"]


def test_outside_task_tools_are_rejected(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    inject(monkeypatch)
    proposal = {"decision": "patch", "reason": "Forbidden tool", "patch": [
        {"op": "replace_action", "transition_id": spec["transitions"][0]["id"], "action": {
            "tool": "compute_refund", "args": {"amount": {"const": 100}, "pct": {"const": 10}}, "output_key": "customer"}}]}
    result = run(task, controller(Stub(proposal, proposal)))
    assert result.terminal == "abstained" and len(result.spec_versions) == 1
    assert not any(c["tool"] == "compute_refund" for c in result.tool_call_records)
    assert any("V041" in d.get("error", "") for d in result.recovery_decisions)


def test_real_adapter_cache_replays_recovery_with_original_usage(monkeypatch, tmp_path):
    from typedflow.llm.cache import SQLiteCache
    from typedflow.llm.ollama import OllamaAdapter
    from typedflow.llm.profiles import OllamaProfile
    task = DEV[0]
    proposal = repair(manual(task))
    inject(monkeypatch)
    profile = OllamaProfile(base_url="http://127.0.0.1:11434", model="qwen3.5:4b", digest="a" * 64,
                            quantization="Q4_K_M", ollama_version="0.40.4", thinking=False, json_mode=True,
                            temperature=0, max_output_tokens=1500, num_ctx=8192, seed_base=4015)
    seen = []
    def transport(path, payload):
        seen.append(path)
        if path == "/api/version":
            return {"version": profile.ollama_version}
        if path == "/api/tags":
            return {"models": [{"name": profile.model, "digest": profile.digest,
                                "details": {"quantization_level": profile.quantization}}]}
        assert payload["format"] == "json" and payload["options"]["seed"] == 4016
        return {"model": profile.model, "done": True, "done_reason": "stop", "message": {"content": json.dumps(proposal)},
                "prompt_eval_count": 40, "eval_count": 20}
    cache = SQLiteCache(tmp_path / "repair.sqlite")
    first = run(task, controller(OllamaAdapter(profile, cache=cache, transport=transport)))
    def offline(*args):
        pytest.fail("Offline repair called a provider")
    second = run(task, controller(OllamaAdapter(profile, cache=cache, offline=True, transport=offline)))
    assert first.terminal == second.terminal == "success"
    assert first.final_output == second.final_output == task["expected"]["value"]
    assert first.cost["recovery_tokens"] == second.cost["recovery_tokens"] == 60
    assert second.recovery_calls[0]["cache_hit"] and not first.recovery_calls[0]["cache_hit"]
    assert second.recovery_calls[0]["model"] == profile.model
    assert seen == ["/api/version", "/api/tags", "/api/chat"]


def test_step_ceiling_blocks_recovery_model_preflight(monkeypatch):
    task = DEV[0]
    spec = manual(task)
    spec["limits"]["max_steps"] = 2
    inject(monkeypatch)
    llm = Stub(repair(spec))
    result = run(task, controller(llm), spec=spec)
    assert result.end_reason == "step_limit" and not llm.requests


def test_default_preflight_budget_supports_small_crm_repair(monkeypatch):
    inject(monkeypatch)
    task = DEV[0]
    llm = Stub(repair(manual(task)))
    result = run(task, RepairController(llm))
    assert result.terminal == "success" and result.cost["repair_calls"] == 1, result.to_dict()
    context = json.loads(llm.requests[0][0][-1]["content"])
    assert context["history"][-1]["failure_record_ref"] == "failure"


def test_replan_output_binding_is_used_by_agent_output_method(monkeypatch):
    task = DEV[0]
    inject(monkeypatch)
    spec = manual(task)
    from typedflow.repair.patch import apply_patch
    candidate = apply_patch(spec, repair(spec)["patch"])
    candidate["transitions"][-1]["action"]["output_key"] = "fresh_result"
    candidate["output"] = {"ref": "fresh_result"}
    llm = Stub({"decision": "replan", "reason": "Use a fresh output binding"}, candidate)
    agent = TypedFlowAgent(spec=spec, inputs=task["inputs"], task=task,
                          fault_config=FaultConfig(task_id=task["task_id"], rate=0.25),
                          recovery_controller=controller(llm))
    result = agent.run()
    assert result.terminal == "success" and agent.synthesize_output() == result.final_output
    assert "fresh_result" in result.belief


def test_explicit_no_repair_policy_fails_without_retry_or_model(monkeypatch):
    inject(monkeypatch, "get_customer", "timeout")
    llm = Stub()
    result = run(DEV[0], controller(llm, mode="none"))
    assert result.terminal == "failed" and result.end_reason == "tool_timeout"
    assert result.tool_calls == 1 and not llm.requests and not result.recovery_decisions
