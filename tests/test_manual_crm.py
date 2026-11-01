import json
from pathlib import Path

import pytest

from tests.helpers.mini_exec import compare, run
from typedflow.catalog import load_domains
from typedflow.validator.tfsm import validate

C = load_domains()
MANUAL = Path("typedflow/baselines/manual")
TASKS = [json.loads(l) for sp in ("dev", "test") for l in open(f"data/tasks/crm/{sp}.jsonl")]


def test_counts():
    assert len(TASKS) == 25
    assert sum(t["split"] == "dev" for t in TASKS) == 5
    assert sum(not t["feasible"] for t in TASKS) == 2
    assert sum(t["requires_branch"] for t in TASKS if t["task_id"].endswith("_01")) == 2


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["task_id"])
def test_manual_sm(task):
    spec = json.loads((MANUAL / f"crm_{task['template']}.json").read_text())
    report = validate(spec, task)
    if not task["feasible"]:
        assert "V041" in report.codes  # required tool is not allowed -> must abstain
        return
    assert report.valid, [i.render() for i in report.errors]
    kind, out = run(spec, task["inputs"], C)
    assert kind == "success"
    assert compare(task["expected"]["value"], out, task["compare"])
