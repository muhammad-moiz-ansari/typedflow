import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

spec = importlib.util.spec_from_file_location("gpu_guard", Path(__file__).parents[1] / "tools/gpu_guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def test_decimal_temperature(monkeypatch):
    monkeypatch.setattr(guard.subprocess, 'run', lambda *a, **k: Mock(stdout='46.44\n'))
    assert guard.temp() == 46.44


def test_finer_cooling_poll_keeps_same_temperature_limit(monkeypatch):
    readings = iter([75, 72, 69])
    monkeypatch.setattr(guard, 'temp', lambda: next(readings))
    sleeps = []
    monkeypatch.setattr(guard.time, 'sleep', sleeps.append)
    assert guard.wait_cool(70, 'test', poll_seconds=5) == 69
    assert sleeps == [5, 5]


def test_refuse_low_memory(monkeypatch):
    monkeypatch.setattr(guard, "available_gib", lambda: 1.9)
    with pytest.raises(SystemExit) as error:
        guard.require_memory(2)
    assert error.value.code == 92


def test_running_child_killed_on_low_memory(monkeypatch):
    monkeypatch.setattr(guard.sys, "argv", ["guard", "--", "python", "child.py"])
    monkeypatch.setattr(guard, "wait_cool", lambda *args: 40)
    memory = iter([3.0, 1.0])
    monkeypatch.setattr(guard, "available_gib", lambda: next(memory))
    child = Mock(pid=123)
    child.poll.return_value = None
    monkeypatch.setattr(guard.subprocess, "Popen", lambda args: child)
    kill = Mock()
    monkeypatch.setattr(guard.subprocess, "run", kill)
    monkeypatch.setattr(guard.time, "sleep", lambda _: None)
    unload = Mock()
    monkeypatch.setattr(guard, "unload", unload)
    with pytest.raises(SystemExit) as error:
        guard.main()
    assert error.value.code == 92
    assert kill.call_args.args[0] == ["taskkill", "/F", "/T", "/PID", "123"]
    unload.assert_called_once()


def test_hint_changes_feedback_only():
    from typedflow.validator.codes import Issue
    issue = Issue(code="V045", message="missing root", hint="existing hint")
    before = issue.model_dump()
    assert "action.output_key" in issue.render()
    assert issue.model_dump() == before


def test_saved_dev_plan_decisions_and_codes_unchanged():
    import json
    from typedflow.catalog import load_domains
    from typedflow.tasks.build_tasks import build_domains
    from typedflow.validator import tfsm, tfdag
    root = Path(__file__).parents[1]
    tasks = {t['task_id']: t for rows in build_domains(['crm', 'product', 'scheduling']).values()
             for t in rows if t['split'] == 'dev'}
    catalog = load_domains(('common', 'crm', 'product', 'scheduling'))
    rows = [json.loads(line) for line in (root / 'results/pilot/g1-qwen35-hints4/runs.jsonl').read_text().splitlines()]
    checked = 0
    for row in rows:
        for version in row['spec_versions']:
            old = version.get('validation_report')
            plan = version.get('spec')
            if old is None or not isinstance(plan, dict):
                continue
            validator = tfdag if plan.get('spec_version') == 'tfdag/1' else tfsm
            new = validator.validate(plan, tasks[row['task_id']], catalog=catalog)
            assert new.valid == old['valid']
            assert [i.code for i in new.errors] == [i['code'] for i in old['errors']]
            checked += 1
    assert checked > 0
