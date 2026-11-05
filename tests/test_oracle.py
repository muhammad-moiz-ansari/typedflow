from copy import deepcopy

import pytest

from typedflow.catalog import store
from typedflow.catalog.registry import load_domains
from typedflow.eval.oracle import evaluate, matches
from typedflow.tasks.build_tasks import build_domains


@pytest.mark.parametrize("mode,expected,actual,passed", [
    ("exact", True, 1, False), ("exact", 1, 1.0, True),
    ("ordered", [1, 2], [2, 1], False),
    ("set", [{"id": 1}, {"id": 2}], [{"id": 2}, {"id": 1}], True),
    ("set", [1, 1], [1], True),
    ("subset_keys", {"id": 1}, {"id": 1, "extra": 2}, True),
    ("subset_keys", {"id": 1}, {}, False),
    ("abs_tol:0.1", 1.0, 1.05, True), ("abs_tol:0.1", 1.0, 1.2, False),
    ("abs_tol:1", 1, True, False), ("abs_tol:1", 1, float("nan"), False),
])
def test_comparison_modes(mode, expected, actual, passed):
    assert matches(expected, actual, mode) is passed


@pytest.mark.parametrize("mode", ["typo", "abs_tol:-1", "abs_tol:nan"])
def test_bad_mode_is_an_error(mode):
    with pytest.raises(ValueError):
        matches(1, 1, mode)


def test_all_reference_answers_and_side_effects():
    for tasks in build_domains(["crm", "product"]).values():
        for task in tasks:
            expected = task["expected"]
            tables = {"records": {str(i): r for i, r in enumerate(task["expected_side_effects"])}}
            terminal = "success" if expected["type"] == "answer" else "abstained"
            output = expected.get("value")
            assert evaluate(task, terminal, output, tables).passed
            assert not evaluate(task, "failed", output, tables).passed
            extra = deepcopy(tables)
            extra["records"]["extra"] = {"unexpected": "write"}
            assert not evaluate(task, terminal, output, extra).passed


def test_real_manual_execution_and_wrong_answer():
    from tests.helpers.mini_exec import run
    from typedflow.baselines.manual.build_product import spec_for

    catalog = load_domains()
    task = build_domains(["product"])["product"][0]
    terminal, answer = run(spec_for(task["template"], task["inputs"]), task["inputs"], catalog)
    assert evaluate(task, terminal, answer, store.STORE).passed
    assert not evaluate(task, terminal, {}, store.STORE).passed


def test_abstention_cannot_deliver_answer():
    task = next(t for t in build_domains(["product"])["product"] if not t["feasible"])
    assert not evaluate(task, "abstained", {"answer": "guess"}, {}).passed
