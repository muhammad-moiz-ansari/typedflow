from copy import deepcopy

import pytest

from typedflow.eval.metrics import summarise
from typedflow.eval.stats import mcnemar_majority, paired_bootstrap


def row(i, *, passed=True, feasible=True, terminal="success", faults=None, rate=0):
    return {"run_id": str(i), "feasible": feasible, "fault_rate": rate,
            "generation": {"parse_valid": True, "contract_valid": True, "regenerated": False},
            "outcome": {"oracle_pass": passed, "terminal": terminal, "runtime_failure": False},
            "faults_realised": faults or [], "recoverable": True, "spec_versions": [{}],
            "cost": {"in_tokens": 10, "out_tokens": 5, "usd": 0, "tool_calls": 3,
                     "repair_calls": 0, "recovery_tokens": 0, "wall_ms": 100,
                     "patch_ops": 0, "recomputed_transitions": 0,
                     "llm_calls_by_purpose": {"generate": 1}}}


def test_conditional_rates_and_unsafe_completion():
    rows = [row(1), row(2, passed=False),
            row(3, feasible=False, terminal="abstained"),
            row(4, passed=False, terminal="abstained")]
    result = summarise(rows)
    assert result["task_success"] == .5
    assert result["executable_rate"] == 1
    assert result["unsafe_completion"] == .25
    assert result["false_abstention"] == pytest.approx(1 / 3)
    assert result["correct_abstention"] == 1
    assert result["recovery_rate"] is None
    assert result["llm_calls_by_purpose"] == {"generate": 4}


def test_recovery_denominator_and_realised_counts():
    fault = {"class": "timeout", "recoverable": True}
    rows = [row(1, faults=[fault, fault], rate=.25),
            row(2, passed=False, faults=[fault], rate=.25), row(3)]
    unrecoverable = deepcopy(rows[0])
    unrecoverable.update(run_id="4", recoverable=False)
    rows.append(unrecoverable)
    result = summarise(rows)
    assert result["recovery_rate"] == .5
    assert result["recovery_by_class"]["timeout"] == {"runs": 2, "rate": .5}
    assert result["realised_fault_counts"]["timeout"] == 5
    assert summarise([])["task_success"] is None
    with pytest.raises(ValueError):
        summarise([rows[0], rows[0]])


def records(values):
    return [{"task_id": str(task), "rep": rep, "success": value}
            for task, reps in enumerate(values) for rep, value in enumerate(reps)]


def test_paired_bootstrap_samples_tasks_and_preserves_pairing():
    a = records([[1, 1, 1], [0, 0, 0]])
    b = records([[0, 0, 0], [1, 1, 1]])
    result = paired_bootstrap(a, b, "success")
    assert result == paired_bootstrap(list(reversed(a)), b, "success")
    assert result["difference"] == 0
    assert (result["ci_low"], result["ci_high"]) == (-1, 1)
    identical = paired_bootstrap(a, a, "success")
    assert identical["ci_low"] == identical["ci_high"] == 0


def test_exact_mcnemar_known_binomial_probability():
    a = records([[1, 1, 0]] * 6)
    b = records([[0, 0, 1]] * 6)
    result = mcnemar_majority(a, b, "success")
    assert result["left_only"] == 6
    assert result["p_value"] == 2 / 64
    assert result["majority_difference"] == 1
    assert mcnemar_majority(a, a, "success")["p_value"] == 1


def test_pairing_and_repetition_checks():
    a = records([[1, 0, 1]])
    for b in [a[:-1], a + [a[0]], []]:
        with pytest.raises(ValueError):
            paired_bootstrap(a, b, "success")
    with pytest.raises(ValueError):
        mcnemar_majority(a[:2], a[:2], "success")
