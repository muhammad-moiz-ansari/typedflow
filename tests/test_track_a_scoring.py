import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from typedflow.eval import track_a_score as scorer


def pinned(tmp_path):
    snapshot = tmp_path / ('a' * 40)
    snapshot.mkdir()
    (snapshot / 'model.safetensors').write_bytes(b'explicitly fake unit-test model')
    manifest = tmp_path / 'model.json'
    manifest.write_text(json.dumps({'model': 'sentence-transformers/all-mpnet-base-v2',
        'revision': snapshot.name, 'snapshot': str(snapshot), 'files_sha256': {
            'model.safetensors': hashlib.sha256((snapshot / 'model.safetensors').read_bytes()).hexdigest()}}))
    return snapshot, manifest


def test_model_verification_rejects_modified_weights(tmp_path):
    snapshot, manifest = pinned(tmp_path)
    assert scorer.verify_model(manifest)[0] == snapshot
    (snapshot / 'model.safetensors').write_bytes(b'modified')
    with pytest.raises(ValueError, match='checksum differs'):
        scorer.verify_model(manifest)


def test_official_failures_are_retained_and_other_conditions_attempted(tmp_path, monkeypatch):
    _, manifest = pinned(tmp_path)
    out = tmp_path / 'out'
    directories = [out / 'S0-rep0', out / 'S1-rep0']
    for path in directories:
        path.mkdir(parents=True)
    monkeypatch.setattr(scorer.worfbench, 'verify_upstream', lambda repo: None)
    monkeypatch.setattr(scorer.track_a, 'export', lambda *args: directories)
    calls = []
    def official(repo, directory, **kwargs):
        calls.append(directory.name)
        if directory == directories[0]:
            raise subprocess.CalledProcessError(1, ['official', 'node_eval.py'])
        return {'scores': {'node': {'f1_score': 1}, 'graph': {'f1_score': 1}}}
    monkeypatch.setattr(scorer, 'invoke_official', official)
    rows = scorer.score(tmp_path, tmp_path, out, tmp_path, manifest)
    assert calls == ['S0-rep0', 'S1-rep0']
    assert [r['status'] for r in rows] == ['failed', 'complete']
    saved = json.loads((out / 'official-scores.json').read_text())
    assert not saved['complete'] and saved['device'] == 'cpu'
    assert 'scores' not in saved['conditions'][0]
    assert (directories[0] / 'scoring_failure.json').is_file()


def test_official_cli_receives_forward_slash_paths_on_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(scorer.worfbench, 'verify_upstream', lambda repo: None)
    for name in ('gold.json', 'pred.json'):
        (tmp_path / name).write_text('[]')
    commands = []
    def run(command, **kwargs):
        commands.append(command)
        for flag in ('--gold_path', '--pred_path', '--eval_output'):
            assert '\\' not in command[command.index(flag) + 1]
        Path(command[-1]).write_text('{"f1_score": 0.5}')
    monkeypatch.setattr(scorer.subprocess, 'run', run)
    result = scorer.invoke_official(tmp_path, tmp_path, model='local pinned model', python='isolated-python')
    assert len(commands) == 2 and result['matching_threshold'] == 0.6
    assert result['scores']['graph']['f1_score'] == 0.5


def test_family_scores_keep_gold_prediction_denominators_aligned(tmp_path, monkeypatch):
    _, manifest = pinned(tmp_path)
    runs, out = tmp_path / 'runs', tmp_path / 'out'
    runs.mkdir()
    directory = out / 'S0-rep0'
    directory.mkdir(parents=True)
    tasks = [{'id': str(i), 'family': f'family{i}', 'input_messages': [],
              'reference_workflow': f'gold{i}'} for i in range(2)]
    rows = [{'task_id': str(i), 'system': 'S0', 'rep': 0, 'workflow': f'pred{i}'} for i in range(2)]
    (runs / 'runs.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
    monkeypatch.setattr(scorer.worfbench, 'verify_upstream', lambda repo: None)
    monkeypatch.setattr(scorer.worfbench, 'load_frozen', lambda data: tasks)
    monkeypatch.setattr(scorer.track_a, 'export', lambda *args: [directory])
    monkeypatch.setattr(scorer, 'invoke_official', lambda *args, **kwargs: {'scores': {}})
    results = scorer.score(tmp_path, runs, out, tmp_path, manifest, by_family=True)
    assert [r['condition'] for r in results] == ['S0-rep0', 'S0-rep0/family0', 'S0-rep0/family1']
    for i in range(2):
        gold = json.loads((directory / f'family{i}/gold.json').read_text())
        pred = json.loads((directory / f'family{i}/pred.json').read_text())
        assert len(gold) == len(pred) == 1
        assert gold[0]['conversations'][-1]['content'] == f'gold{i}'
        assert pred[0]['workflow'] == f'pred{i}'


def test_per_task_statistics_require_exact_alignment_and_official_means(tmp_path):
    index = [{'task_id': 't1', 'system': 'S0', 'rep': 0}]
    (tmp_path / 'task-index.json').write_text(json.dumps(index))
    metric = {'precision': .5, 'recall': .5, 'f1_score': .5}
    row = dict(index[0], status='complete', node=metric, graph=metric)
    (tmp_path / 'per-task-scores.jsonl').write_text(json.dumps(row) + '\n')
    assert scorer.verify_details(tmp_path, {'node': metric, 'graph': metric})['official_cli_means_match']
    with pytest.raises(ValueError, match='do not reproduce'):
        scorer.verify_details(tmp_path, {'node': dict(metric, f1_score=.6), 'graph': metric})
