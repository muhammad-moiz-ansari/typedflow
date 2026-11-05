"""Ordinary-checkout three-domain regression (I1, I5): no scratch assembly, no git refs.

Exercises the integrated task builder, manual workflows, real Sherpa runtime and
the shared oracle with the code that is actually in this branch.
"""
import json
from collections import Counter
from pathlib import Path

import pytest

pytest.importorskip("sherpa_ai", reason="Requires the pinned Sherpa optional dependency")
from typedflow.catalog import load_domains
from typedflow.eval.oracle import evaluate
from typedflow.runtime.agent import run_workflow
from typedflow.tasks.build_tasks import build_domains
from typedflow.tasks.scheduling_builder import manual_for_task

DOMAINS = ("crm", "product", "scheduling")
MANUAL = Path("typedflow/baselines/manual")
BUILT = build_domains(list(DOMAINS))
TASKS = [t for d in DOMAINS for t in BUILT[d]]
CATALOG = load_domains(("common", *DOMAINS, "toy_weather"))


def test_task_counts_splits_and_infeasible_cases_match_the_plan():
    assert len(TASKS) == 75 and len({t["task_id"] for t in TASKS}) == 75
    for domain in DOMAINS:
        tasks = BUILT[domain]
        assert Counter(t["split"] for t in tasks) == {"dev": 5, "test": 20}, domain
        assert sum(1 for t in tasks if t["split"] == "test" and not t["feasible"]) == 2, domain
        assert sum(1 for t in tasks if t["split"] == "dev" and not t["feasible"]) == 0, domain
    assert sum(t["split"] == "test" for t in TASKS) == 60
    assert sum(not t["feasible"] for t in TASKS) == 6


def test_fifteen_manual_workflows_exist_five_per_domain():
    for domain in DOMAINS:
        assert len(list(MANUAL.glob(f"{domain}_*.json"))) == 5, domain


def manual_spec(task):
    if task["domain"] == "scheduling":
        return manual_for_task(task)
    spec = json.loads((MANUAL / f"{task['domain']}_{task['template']}.json").read_text())
    needed = {t["action"]["tool"] for t in spec["transitions"] if "action" in t}
    if needed <= set(task["allowed_tools"]):
        return spec
    return {"spec_version": "tfsm/1", "inputs": spec["inputs"], "initial": "start",  # infeasible: abstain
            "states": [{"name": "start"}, {"name": "abstain", "terminal": "abstained"}],
            "transitions": [{"id": "missing", "trigger": "missing", "source": "start", "dest": "abstain"}],
            "output": {"ref": "unused"}}


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["task_id"])
def test_every_task_passes_the_shared_oracle_with_its_manual_workflow(task):
    result = run_workflow(manual_spec(task), task["inputs"], task=task, catalog=CATALOG)
    verdict = evaluate(task, result.terminal, result.final_output, result.final_store)
    assert verdict.passed, (task["task_id"], verdict.errors, result.to_dict())
    if not task["feasible"]:
        assert result.terminal == "abstained" and result.final_output is None
