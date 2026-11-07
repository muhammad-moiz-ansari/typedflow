import copy
import json
from pathlib import Path
import pytest
from tools.run_reduced_heldout import selected_tasks, PLAN


def test_predeclared_selection_covers_every_template_without_outcome_filter():
    plan = json.loads(PLAN.read_text())
    tasks = selected_tasks(plan)
    assert len(tasks) == 15
    assert len({(t['domain'], t['template']) for t in tasks}) == 15
    assert all(t['split'] == 'test' for t in tasks)
    assert [t['task_id'] for t in tasks] == [t['task_id'] for t in plan['tasks']]


def test_selection_rejects_changed_data_hash_and_duplicate_template():
    plan = json.loads(PLAN.read_text())
    changed = copy.deepcopy(plan)
    changed['task_sources'][0]['sha256'] = 'bad'
    with pytest.raises(ValueError, match='source changed'):
        selected_tasks(changed)
    changed = copy.deepcopy(plan)
    changed['tasks'][1] = changed['tasks'][0]
    with pytest.raises(ValueError, match='Invalid fixed task'):
        selected_tasks(changed)


def test_selection_rejects_posthoc_variant_or_repetition_change():
    plan = json.loads(PLAN.read_text())
    changed = copy.deepcopy(plan)
    changed['tasks'][0]['task_id'] = changed['tasks'][0]['task_id'].replace('_02', '_03')
    with pytest.raises(ValueError, match='first-ID rule'):
        selected_tasks(changed)
    changed = copy.deepcopy(plan)
    changed['repetitions'] = [0]
    with pytest.raises(ValueError, match='scope changed'):
        selected_tasks(changed)
