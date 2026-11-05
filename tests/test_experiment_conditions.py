"""Condition/caching safeguards without model or Sherpa dependencies."""

from copy import deepcopy
import sqlite3

import pytest

from typedflow.experiments.conditions import Condition, conditions
from typedflow.experiments.model_io import CapturedLLM, logical_totals
from typedflow.experiments.pilot import main, open_cache
from typedflow.generator.llm_protocol import LLMResult
from typedflow.repair.budget import BudgetLimits

PROFILE = {"model": "fixture", "digest": "a" * 64, "seed_base": 4015, "num_ctx": 8192}


def test_grid_definitions_and_non_equivalent_cap_ten():
    primary = conditions("g2", "qwen35")
    assert len(primary) == 10 and {c.system for c in primary} == {"B0", "E0", "E1", "E3", "TF"}
    assert len(conditions("g2x", "qwen3")) == 10
    sweep = conditions("g3", "qwen35")
    assert {c.budgets.repair_calls for c in sweep} == {0, 1, 2, 4, 10}
    assert all((c.budgets.tool_calls, c.budgets.recovery_tokens) == (20, 4000) for c in sweep)
    e3 = next(c for c in primary if c.system == "E3" and c.fault_rate == .25)
    tf10 = next(c for c in sweep if c.budgets.repair_calls == 10)
    assert e3.effective(PROFILE, "stub") != tf10.effective(PROFILE, "stub")
    assert e3.budgets == BudgetLimits(10, 60, 40000)
    tf2 = next(c for c in primary if c.system == "TF" and c.fault_rate == .25)
    sweep2 = next(c for c in sweep if c.budgets.repair_calls == 2)
    assert tf2.effective(PROFILE, "stub") == sweep2.effective(PROFILE, "stub")
    assert tf2.condition_id(PROFILE, "stub") != sweep2.condition_id(PROFILE, "stub")


def test_ablation_and_condition_identity_isolation():
    ablations = conditions("abl", "qwen35")
    assert [(c.static_validation, c.include_history) for c in ablations] == [(False, True), (True, False)]
    condition = Condition("g3", "TF", "qwen35", .25)
    identities = {condition.condition_id(PROFILE, "stub"), condition.condition_id(PROFILE, "live"),
                  condition.condition_id(dict(PROFILE, digest="b" * 64), "stub"),
                  Condition("g3", "TF", "qwen35", .25, BudgetLimits(4, 20, 4000)).condition_id(PROFILE, "stub")}
    assert len(identities) == 4
    with pytest.raises(ValueError):
        Condition("g2", "B0", "qwen35", .25)
    with pytest.raises(ValueError):
        Condition("g1", "TF", "qwen35", .25)


def test_initial_response_memo_keeps_rep_and_settings_independent():
    class Stub:
        count = 0
        def complete(self, messages, purpose, rep=0):
            self.count += 1
            return LLMResult("{}", 10, 5, 2)
    stub = Stub()
    memo = {}
    capture = CapturedLLM(stub, PROFILE, memo=memo)
    messages = [{"role": "user", "content": "prompt"}]
    capture.complete(messages, "generate", 0)
    capture.complete(deepcopy(messages), "generate", 0)
    capture.complete(messages, "generate", 1)
    CapturedLLM(stub, dict(PROFILE, digest="b" * 64), memo=memo).complete(messages, "generate", 0)
    assert stub.count == 3
    assert [r["cache_hit"] for r in capture.records] == [False, True, False]
    totals = logical_totals(capture.records)
    assert totals["in_tokens"] == 30 and totals["inference_in_tokens"] == 20
    assert totals["usage_complete"] and [r["rep"] for r in capture.records] == [0, 0, 1]


def test_unknown_usage_and_provider_errors_are_explicit():
    class Offline:
        def complete(self, *args):
            raise RuntimeError("offline cache miss")
    capture = CapturedLLM(Offline(), PROFILE, memo={})
    for _ in range(2):
        with pytest.raises(RuntimeError):
            capture.complete([{"role": "user", "content": "p"}], "generate")
    assert len(capture.records) == 2 and not logical_totals(capture.records)["usage_complete"]
    assert capture.records[0]["in_tokens"] is None and capture.records[0]["error"]


def test_stub_and_live_caches_never_mix_and_unknown_cache_is_preserved(tmp_path):
    path = tmp_path / "calls.sqlite"
    one = {"evidence_kind": "stubbed_dev_pilot", "profile_sha256": "a"}
    open_cache(path, one)
    open_cache(path, one)
    with pytest.raises(ValueError, match="origin"):
        open_cache(path, dict(one, evidence_kind="local_model_dev_pilot"))
    unknown = tmp_path / "unproven.sqlite"
    with sqlite3.connect(unknown) as db:
        db.execute("CREATE TABLE completions_v1 (key TEXT PRIMARY KEY, result TEXT NOT NULL)")
        db.execute("INSERT INTO completions_v1 VALUES ('key','{}')")
    original = unknown.read_bytes()
    with pytest.raises(ValueError, match="origin"):
        open_cache(unknown, one)
    assert unknown.read_bytes() == original


def test_live_cli_requires_explicit_permission_before_reading_files(tmp_path):
    with pytest.raises(SystemExit) as error:
        main(["--mode", "live", "--models", str(tmp_path / "missing.yaml"), "--model", "qwen35",
              "--experiments", "g2", "--cache", str(tmp_path / "cache.sqlite"), "--out-dir", str(tmp_path / "out")])
    assert error.value.code == 2 and not list(tmp_path.iterdir())
