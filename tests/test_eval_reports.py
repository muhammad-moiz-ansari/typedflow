from copy import deepcopy
import json

import pytest

from tests.test_eval_metrics_stats import row
from typedflow.eval.failure_sampler import export_failures, sample_failures
from typedflow.eval.tables import build_tables


def run(i, domain="crm", system="TF"):
    return {**row(i, passed=False), "task_id": f"{domain}-{i}", "rep": 0,
            "condition_id": system, "exp_id": "g2", "system": system,
            "model": "local", "representation": "tfsm", "domain": domain,
            "spec_versions": [], "trace": []}


def test_offline_tables_and_mixed_condition_rejection(tmp_path):
    rows = [run(i) for i in range(3)]
    rows[0]["outcome"]["oracle_pass"] = True
    result = build_tables(rows, tmp_path)
    assert result["TF"]["metrics"]["task_success"] == pytest.approx(1 / 3)
    assert json.loads((tmp_path / "summary.json").read_text()) == result
    assert "mean_recovery_tokens" in (tmp_path / "conditions.csv").read_text()
    other = deepcopy(rows[0])
    other.update(run_id="other", fault_rate=.25)
    with pytest.raises(ValueError):
        build_tables(rows + [other], tmp_path)


def test_stratified_sampling_stable_sparse_and_human_labels_preserved(tmp_path):
    rows = [run(i, "product" if i % 2 else "crm") for i in range(30)]
    selected = sample_failures(rows)
    assert len(selected) == 10
    assert sum(r["domain"] == "crm" for r in selected) == 5
    assert selected == sample_failures(list(reversed(rows)))
    sparse = [run("sparse", system="E0")]
    assert sample_failures(sparse) == sparse
    tasks = {r["task_id"]: {"objective": "Test objective"} for r in rows}
    assert len(export_failures(rows, tasks, tmp_path)) == 10
    assert len(list(tmp_path.glob("*.md"))) == 10
    assert ",label,notes," in (tmp_path / "failure_labels.csv").read_text()
    with pytest.raises(FileExistsError):
        export_failures(rows, tasks, tmp_path)
