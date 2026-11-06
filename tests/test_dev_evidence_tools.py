import json
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).parents[1]


def test_controlled_schedule_has_only_the_requested_first_fault():
    from typedflow.runtime.faults import scheduled_fault
    choose = runpy.run_path(str(ROOT / 'tools/live_dev_acceptance.py'))['schedule']
    for kind in ('timeout', 'unavailable', 'schema_drift'):
        config = choose('crm_order_count_01', kind)
        assert scheduled_fault(config, 'list_orders', 1) == kind
        for tool, k in (('get_customer', 1), ('count_items', 1), ('list_orders', 2), ('list_orders_backup', 1)):
            assert scheduled_fault(config, tool, k) is None


def test_report_keeps_failed_runs_and_separates_execution_from_correctness():
    report = runpy.run_path(str(ROOT / 'tools/dev_batch_report.py'))['report']
    data = report(ROOT / 'results/devbatch_20261106/r1-g1')
    assert data['rows'] == 21
    assert sum(data['groups'][s]['runs'] for s in ('B0', 'G1-A', 'G1-A-dag', 'G1-B-dag', 'E0', 'G1-U2', 'G1-V2')) == 21
    assert data['groups']['G1-B-dag']['oracle_pass'] == 3
    assert data['groups']['E0']['oracle_pass'] == 1
    assert sum(data['end_reasons'].values()) == 21


def test_report_rejects_test_split(tmp_path):
    report = runpy.run_path(str(ROOT / 'tools/dev_batch_report.py'))['report']
    (tmp_path / 'runs.jsonl').write_text(json.dumps({'split': 'test', 'task_id': 'crm_order_count_02'}))
    with pytest.raises(ValueError, match='dev records only'):
        report(tmp_path)
