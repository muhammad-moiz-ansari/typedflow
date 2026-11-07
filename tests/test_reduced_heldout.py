import copy
import hashlib
import json
from pathlib import Path
import pytest
from tools.run_reduced_heldout import selected_tasks, PLAN


@pytest.fixture
def recorded_tasks(tmp_path):
    """Restore exact recorded bytes, not checkout-dependent line endings.

    The frozen product file was CRLF locally; Git stores/checks it out as LF.
    Production selection remains byte-strict. Only temporary test inputs are
    reconstructed, and only if their full SHA-256 equals the recorded digest.
    """
    plan = json.loads(PLAN.read_text())
    repo = Path(__file__).resolve().parents[1]
    for source in plan['task_sources']:
        data = (repo / source['path']).read_bytes()
        lf = data.replace(b'\r\n', b'\n')
        exact = next((candidate for candidate in (data, lf, lf.replace(b'\n', b'\r\n'))
                      if hashlib.sha256(candidate).hexdigest() == source['sha256']), None)
        assert exact is not None, 'Task contents differ beyond recorded newline representation'
        destination = tmp_path / source['path']
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(exact)
    return tmp_path


def test_predeclared_selection_covers_every_template_without_outcome_filter(recorded_tasks):
    plan = json.loads(PLAN.read_text())
    tasks = selected_tasks(plan, root=recorded_tasks)
    assert len(tasks) == 15
    assert len({(t['domain'], t['template']) for t in tasks}) == 15
    assert all(t['split'] == 'test' for t in tasks)
    assert [t['task_id'] for t in tasks] == [t['task_id'] for t in plan['tasks']]


def test_selection_rejects_changed_data_hash_and_duplicate_template(recorded_tasks):
    plan = json.loads(PLAN.read_text())
    changed = copy.deepcopy(plan)
    changed['task_sources'][0]['sha256'] = 'bad'
    with pytest.raises(ValueError, match='source changed'):
        selected_tasks(changed, root=recorded_tasks)
    changed = copy.deepcopy(plan)
    changed['tasks'][1] = changed['tasks'][0]
    with pytest.raises(ValueError, match='Invalid fixed task'):
        selected_tasks(changed, root=recorded_tasks)


def test_selection_rejects_posthoc_variant_or_repetition_change(recorded_tasks):
    plan = json.loads(PLAN.read_text())
    changed = copy.deepcopy(plan)
    changed['tasks'][0]['task_id'] = changed['tasks'][0]['task_id'].replace('_02', '_03')
    with pytest.raises(ValueError, match='first-ID rule'):
        selected_tasks(changed, root=recorded_tasks)
    changed = copy.deepcopy(plan)
    changed['repetitions'] = [0]
    with pytest.raises(ValueError, match='scope changed'):
        selected_tasks(changed, root=recorded_tasks)


def test_production_selection_still_rejects_normalized_recorded_bytes(recorded_tasks):
    plan = json.loads(PLAN.read_text())
    product = recorded_tasks / 'data/tasks/product/test.jsonl'
    exact = product.read_bytes()
    assert b'\r\n' in exact
    product.write_bytes(exact.replace(b'\r\n', b'\n'))
    with pytest.raises(ValueError, match='source changed'):
        selected_tasks(plan, root=recorded_tasks)
