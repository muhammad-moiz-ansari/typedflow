import json
from copy import deepcopy

import pytest

from typedflow.eval import audit as au

H = "a" * 64


def good_row(run_id="r1", cond="c1", task="t1", rep=0):
    return {
        "run_id": run_id, "condition_id": cond, "task_id": task, "rep": rep, "seed": 4015,
        "decoding_seed": 4015 + rep, "experiment_valid": True, "evidence_kind": "local_model_run",
        "prompt_sha256": {"generate": H}, "task_sha256": H, "fault_rate": 0,
        "model_profile": {"digest": H, "seed_base": 4015},
        "provenance": {"git_sha": "x", "sherpa_sha": "y", "source_sha256": H, "git_dirty": False},
        "cost": {"usage_complete": True, "in_tokens": 30, "out_tokens": 5,
                 "inference_in_tokens": 10, "inference_out_tokens": 2},
        "llm_calls": [{"purpose": "generate", "in_tokens": 10, "out_tokens": 2, "cache_hit": False},
                      {"purpose": "regenerate", "in_tokens": 20, "out_tokens": 3, "cache_hit": True}],
        "outcome": {"terminal": "success"}, "faults_realised": [], "faults_rejected": [],
        "recovery_decisions": [], "spec_versions": [{"version": 0}, {"version": 1}], "trace": [],
        "generation": {"status": "ok"}, "initial_plan_id": "p" * 64, "condition": {"system": "S"},
    }


def messages(row):
    return [m for _, m in au.audit_row(row)]


def test_clean_row_and_clean_set_have_no_findings():
    assert au.audit_row(good_row()) == []
    report = au.audit([good_row("a", rep=0), good_row("b", cond="c2", rep=0)])
    assert report["errors"] == 0 and report["rows"] == 2 and report["valid_rows"] == 2


@pytest.mark.parametrize("mutate,expected", [
    (lambda r: r.pop("cost"), "missing fields"),
    (lambda r: r.update(task_sha256="nope"), "task_sha256"),
    (lambda r: r["provenance"].update(git_sha=""), "provenance.git_sha"),
    (lambda r: r["model_profile"].update(digest="d8b0"), "model_profile.digest"),
    (lambda r: r.update(decoding_seed=1), "decoding_seed"),
    (lambda r: r["cost"].update(in_tokens=999), "cost.in_tokens"),
    (lambda r: r["cost"].update(inference_in_tokens=30), "fresh"),
    (lambda r: r["llm_calls"][0].update(in_tokens=None), "unknown must not become zero"),
    (lambda r: r["cost"].update(usage_complete="yes"), "boolean"),
    (lambda r: r.update(faults_realised=[{"class": "x"}]), "fault_rate 0"),
    (lambda r: r.update(spec_versions=[{"version": 0}, {"version": 2}]), "consecutive"),
])
def test_each_contract_violation_is_reported_as_an_error(mutate, expected):
    row = good_row()
    mutate(row)
    found = [(s, m) for s, m in au.audit_row(row) if expected in m]
    assert found and found[0][0] == "error", au.audit_row(row)


def test_missing_usage_stays_unknown_when_flagged_incomplete():
    row = good_row()
    row["llm_calls"][0]["in_tokens"] = None
    row["cost"]["usage_complete"] = False
    assert not [m for s, m in au.audit_row(row) if s == "error"]


def test_invalid_rows_are_counted_and_listed_never_dropped():
    bad = good_row("bad", cond="c2")
    bad["experiment_valid"] = False
    report = au.audit([good_row(), bad])
    assert report["rows"] == 2 and report["valid_rows"] == 1 and report["invalid_rows"] == ["bad"]
    assert report["warnings"] >= 1 and report["errors"] == 0


def test_identity_collisions_and_shared_seeds_are_errors():
    report = au.audit([good_row("same"), good_row("same", cond="c2")])
    assert any("run_id appears 2 times" in f["message"] for f in report["findings"])
    report = au.audit([good_row("a"), good_row("b")])  # same condition/task/rep
    assert any("appears 2 times" in f["message"] and "condition" in f["message"] for f in report["findings"])
    a, b = good_row("a", rep=0), good_row("b", cond="c2", rep=1)
    b["decoding_seed"] = a["decoding_seed"]
    b["model_profile"]["seed_base"] = a["decoding_seed"] - 1
    assert any("not independent" in f["message"] for f in au.audit([a, b])["findings"])


def test_initial_plan_may_not_be_shared_across_tasks_or_repetitions():
    a, b = good_row("a", task="t1"), good_row("b", cond="c2", task="t2")
    assert any("shared across" in f["message"] for f in au.audit([a, b])["findings"])
    c = good_row("c", cond="c3")  # same task and rep: sharing is the intended design
    assert not any("shared across" in f["message"] for f in au.audit([good_row("a"), c])["findings"])


def test_cli_exit_codes_and_malformed_input(tmp_path, capsys):
    path = tmp_path / "runs.jsonl"
    path.write_text(json.dumps(good_row()) + "\n")
    assert au.main([str(path)]) == 0
    broken = deepcopy(good_row())
    broken["cost"]["in_tokens"] = 1
    path.write_text(json.dumps(broken) + "\n")
    assert au.main([str(path)]) == 1
    path.write_text("{not json\n")
    assert au.main([str(path)]) == 2
    assert "malformed JSON" in capsys.readouterr().err
