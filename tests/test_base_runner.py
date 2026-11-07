import json
from pathlib import Path

import pytest

pytest.importorskip('langgraph', reason='Optional R-L dependency')
pytest.importorskip('sherpa_ai', reason='Pinned runtime dependency')
from typedflow.catalog import load_domains
from typedflow.eval import base_run
from typedflow.llm.profiles import load_profile
from typedflow.tasks.build_tasks import build_domains

ROOT = Path(__file__).resolve().parents[1]


def test_manual_control_no_recovery_versus_fixed_retry(monkeypatch):
    task = next(t for t in build_domains(('crm',))['crm'] if t['split'] == 'dev')
    monkeypatch.setattr('typedflow.runtime.faults.scheduled_fault',
        lambda config, tool, k: 'timeout' if tool == 'get_customer' and k == 1 else None)
    catalog = load_domains(('common', 'crm'))
    no_recovery = base_run.manual(task, catalog, 'M0', .25, 0)
    fixed = base_run.manual(task, catalog, 'M1', .25, 0)
    assert not no_recovery['oracle']['passed'] and fixed['oracle']['passed']
    assert fixed['native_runtime']['recovery_decisions'][0]['decision'] == 'retry'
    assert no_recovery['llm_calls'] == fixed['llm_calls'] == []
    assert no_recovery['in_tokens'] == fixed['out_tokens'] == 0


def test_all_three_domain_dev_manual_controls_and_resume(tmp_path):
    tasks = [t for values in build_domains(('crm', 'product', 'scheduling')).values()
             for t in values if t['split'] == 'dev']
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    result = base_run.grid(tasks, profile, tmp_path / 'out', tmp_path / 'unused.sqlite',
                          rates=(0.,), systems=('M0', 'M1'))
    assert result['rows'] == 30 and all(r['correct'] == r['attempted'] for r in result['groups'])
    path = tmp_path / 'out/runs.jsonl'
    before = path.read_bytes()
    base_run.grid(tasks, profile, tmp_path / 'out', tmp_path / 'unused.sqlite',
                  rates=(0.,), systems=('M0', 'M1'))
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match='Base resume source/settings differ'):
        base_run.grid(tasks, profile, tmp_path / 'out', tmp_path / 'unused.sqlite',
                      rates=(0., .25), systems=('M0', 'M1'))


def test_combined_runner_preserves_native_rl_and_explicit_invalid_rows(tmp_path, monkeypatch):
    task = next(t for t in build_domains(('crm',))['crm'] if t['split'] == 'dev')
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    def fixture_grid(tasks, profile, output, cache, **kwargs):
        output.mkdir()
        row = {'run_id': 'explicit-test-native-id', 'task_id': task['task_id'], 'fault_rate': 0., 'rep': 0,
            'terminal': 'failed', 'final_output': None, 'final_store': {'tickets': {}, 'meetings': {}},
            'oracle': {'passed': False, 'errors': ['fixture provider failure']},
            'experiment_valid': False, 'faults_realised': [], 'faults_rejected': [], 'tool_calls': [],
            'llm_calls': [], 'usage': {'usage_complete': False, 'in_tokens': 0, 'out_tokens': 0}}
        (output / 'runs.jsonl').write_text(json.dumps(row) + '\n')
    monkeypatch.setattr(base_run.rl_run, 'grid', fixture_grid)
    result = base_run.grid([task], profile, tmp_path / 'out', tmp_path / 'cache.sqlite', rates=(0.,))
    assert result['rows'] == 3 and result['invalid'] == 1 and result['status'] == 'reporting_blocked'
    rows = [json.loads(s) for s in (tmp_path / 'out/runs.jsonl').read_text().splitlines()]
    copied = next(r for r in rows if r['system'] == 'R-L')
    assert copied['source_run_id'] == 'explicit-test-native-id'
    assert copied['in_tokens'] is None and copied['native_rl']['experiment_valid'] is False
    group = next(r for r in result['groups'] if r['system'] == 'R-L')
    assert group['mean_in_tokens'] is None and group['unknown_usage_rows'] == 1
