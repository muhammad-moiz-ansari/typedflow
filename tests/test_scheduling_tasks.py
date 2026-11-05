"""Task reproducibility, strata, capability abstention and solver isolation."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import pytest

from typedflow.catalog import load_domains, store
from typedflow.tasks.scheduling_builder import TEMPLATES, build_all, manual_for_task
from typedflow.validator.tfsm import validate
from typedflow.baselines.manual.build_scheduling import plans

C = load_domains(("common", "scheduling"))


@pytest.fixture(scope="module")
def tasks():
    return build_all()


@pytest.fixture(autouse=True)
def isolated_store():
    store.reset()
    yield
    store.reset()


def test_counts_difficulty_splits_and_unique_parameters(tasks):
    assert len(tasks) == len({t["task_id"] for t in tasks}) == 25
    assert Counter(t["split"] for t in tasks) == {"dev": 5, "test": 20}
    assert Counter(t["difficulty"] for t in tasks if t["split"] == "dev") == {"easy": 1, "medium": 2, "hard": 2}
    assert sum(t["requires_branch"] for t in tasks if t["split"] == "dev") == 2
    assert sum(not t["feasible"] for t in tasks) == 2
    assert all(t["split"] == "test" and t["expected"] == {"type": "abstain"}
               and not t["expected_side_effects"] for t in tasks if not t["feasible"])
    for template in TEMPLATES:
        cases = [t for t in tasks if t["template"] == template.NAME]
        assert len({json.dumps(t["inputs"], sort_keys=True) for t in cases}) == 5
        if template.REQUIRES_BRANCH:
            assert len({template.stratum(t["inputs"], C) for t in cases}) == 2


def test_builder_reproducible_and_preserves_external_store(tasks):
    store.reset()
    store.STORE["tickets"]["outside"] = {"ticket_id": "outside"}
    before = deepcopy(store.STORE)
    assert build_all() == tasks and store.STORE == before
    store.reset()
    for split in ("dev", "test"):
        path = Path(f"data/tasks/scheduling/{split}.jsonl")
        expected = "".join(json.dumps(t, sort_keys=True) + "\n" for t in tasks if t["split"] == split)
        assert path.read_text(encoding="utf-8") == expected


def test_authored_manual_files_are_reproducible():
    generated = plans()
    assert len(generated) == 5
    for name, spec in generated.items():
        assert json.loads(Path(f"typedflow/baselines/manual/{name}.json").read_text()) == spec


def test_every_case_has_a_valid_capability_selected_plan(tasks):
    for task in tasks:
        report = validate(manual_for_task(task), task, catalog=C)
        assert report.valid, (task["task_id"], [e.render() for e in report.errors])
        altered = dict(task, expected={"type": "wrong"}, feasible=not task["feasible"])
        assert manual_for_task(altered) == manual_for_task(task)
        if not task["feasible"]:
            normal = json.loads(Path(f"typedflow/baselines/manual/scheduling_{task['template']}.json").read_text())
            assert "V041" in validate(normal, task, catalog=C).codes
            assert "book_meeting" not in task["allowed_tools"]
            assert not any(C.get(name).side_effect for name in task["allowed_tools"])


def test_reference_solvers_do_not_read_manual_graphs_or_intersection(monkeypatch, tasks):
    def forbidden(*args, **kwargs):
        pytest.fail("Reference solver consulted a plan/graph execution helper")
    monkeypatch.setattr("typedflow.baselines.manual.build_scheduling.plans", forbidden)
    # Slots are independently calculated in Python instead of calling the
    # catalog's intersection function, so a common workflow/tool bug is visible.
    from dataclasses import replace
    from typedflow.catalog.registry import Catalog
    catalog = Catalog(dict(C.registry, intersect_free_slots=replace(C.get("intersect_free_slots"), fn=forbidden)))
    for template in TEMPLATES:
        task = next(t for t in tasks if t["template"] == template.NAME and t["split"] == "dev")
        store.reset()
        actual, effects = template.solve(task["inputs"], catalog)
        assert actual == task["expected"]["value"] and effects == task["expected_side_effects"]
    store.reset()
