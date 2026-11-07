"""Text-mode Track A pairing, resume, reference isolation and failure replay."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from typedflow.eval import track_a as track
from typedflow.eval import track_a_audit
from typedflow.llm.cache import OfflineCacheMiss
from typedflow.llm.profiles import load_profile

ROOT = Path(__file__).resolve().parents[1]
GOOD = 'Node:\n1: complete task\nEdges:(START,1) (1,END)'


def tasks():
    return [{'id': 'fixture', 'family': 'embodied_planning', 'source': 'alfworld',
             'input_messages': [{'role': 'user', 'content': 'Do the fixture task'}],
             'reference_workflow': 'SECRET_REFERENCE_NEVER_GENERATE'}]


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(track.wb, 'verify_upstream', lambda repo: None)
    monkeypatch.setattr(track.wb, 'official_messages', lambda task, repo: deepcopy(task['input_messages']))
    return load_profile(ROOT / 'configs/models.yaml', 'qwen35')


class Transport:
    def __init__(self, profile, fail=False):
        self.profile, self.fail, self.chat = profile, fail, []

    def __call__(self, path, payload):
        if path == '/api/version':
            return {'version': self.profile.ollama_version}
        if path == '/api/tags':
            return {'models': [{'name': self.profile.model, 'digest': self.profile.digest,
                               'details': {'quantization_level': self.profile.quantization}}]}
        assert path == '/api/chat' and 'format' not in payload
        assert 'SECRET_REFERENCE' not in json.dumps(payload)
        self.chat.append(deepcopy(payload))
        if self.fail:
            raise OSError('controlled transport failure')
        text = GOOD if len(payload['messages']) > 1 else 'bad'
        return {'model': self.profile.model, 'done': True, 'done_reason': 'stop',
                'message': {'content': text}, 'prompt_eval_count': 10, 'eval_count': 5}


def invoke(tmp_path, profile, transport=None, **kwargs):
    return track.run(tasks(), profile, tmp_path / 'upstream', tmp_path / 'calls.sqlite',
                     tmp_path / 'live', reps=2, offline=False, transport=transport, **kwargs)


def test_text_pairing_repetitions_resume_and_exports(tmp_path, setup):
    transport = Transport(setup)
    summary = invoke(tmp_path, setup, transport)
    assert summary['rows'] == 4 and summary['structurally_valid'] == 2
    assert len(transport.chat) == 4  # paired first call + S1 regen, per rep
    assert {p['options']['seed'] for p in transport.chat} == {4015, 4016}
    rows = [json.loads(s) for s in (tmp_path / 'live/runs.jsonl').read_text().splitlines()]
    assert rows[0]['llm_calls'][0]['messages_sha256'] == rows[1]['llm_calls'][0]['messages_sha256']
    assert rows[1]['llm_calls'][0]['usage']['cache_hit'] is True
    invoke(tmp_path, setup, transport)
    assert len(transport.chat) == 4
    # Interrupted write: resume the missing row, reusing already saved calls.
    path = tmp_path / 'live/runs.jsonl'
    path.write_text('\n'.join(path.read_text().splitlines()[:-1]) + '\n')
    invoke(tmp_path, setup, transport)
    assert len(transport.chat) == 4 and len(path.read_text().splitlines()) == 4


def test_changed_profile_rejected_without_inference(tmp_path, setup):
    transport = Transport(setup)
    invoke(tmp_path, setup, transport)
    before = (tmp_path / 'live/runs.jsonl').read_bytes()
    changed = setup.model_copy(update={'max_output_tokens': setup.max_output_tokens + 1})
    with pytest.raises(ValueError, match='Resume settings/source/tasks differ'):
        invoke(tmp_path, changed, transport)
    assert len(transport.chat) == 4 and (tmp_path / 'live/runs.jsonl').read_bytes() == before


def test_errors_retained_paired_and_offline_replayed(tmp_path, setup):
    transport = Transport(setup, fail=True)
    summary = invoke(tmp_path, setup, transport)
    assert summary['provider_invalid'] == 4 and len(transport.chat) == 2
    def forbidden(*args):
        raise AssertionError('offline replay attempted network')
    replay = track.run(tasks(), setup, tmp_path / 'upstream', tmp_path / 'calls.sqlite',
                       tmp_path / 'replay', reps=2, offline=True,
                       replay_source=tmp_path / 'live', transport=forbidden)
    assert replay['provider_invalid'] == 4 and replay['fresh_calls'] == 0
    original = [json.loads(s) for s in (tmp_path / 'live/runs.jsonl').read_text().splitlines()]
    repeated = [json.loads(s) for s in (tmp_path / 'replay/runs.jsonl').read_text().splitlines()]
    assert [r['error'] for r in original] == [r['error'] for r in repeated]
    assert all(not r['usage_complete'] for r in repeated)


def test_offline_cache_miss_stops_without_fabricating_row(tmp_path, setup):
    with pytest.raises(OfflineCacheMiss):
        track.run(tasks(), setup, tmp_path / 'upstream', tmp_path / 'empty.sqlite',
                  tmp_path / 'miss', reps=1, offline=True)
    assert (tmp_path / 'miss/runs.jsonl').read_text() == ''
    assert json.loads((tmp_path / 'miss/manifest.json').read_text())['status'] == 'interrupted'


def test_scoring_refuses_incomplete_or_failed_observations(tmp_path, setup, monkeypatch):
    monkeypatch.setattr(track.wb, 'load_frozen', lambda data: tasks())
    invoke(tmp_path, setup, Transport(setup, fail=True))
    with pytest.raises(ValueError, match='Official scoring blocked'):
        track.export(tmp_path, tmp_path / 'live', tmp_path / 'scores')


def test_official_export_contains_every_selected_task_and_condition(tmp_path, setup, monkeypatch):
    monkeypatch.setattr(track.wb, 'load_frozen', lambda data: tasks())
    invoke(tmp_path, setup, Transport(setup))
    directories = track.export(tmp_path, tmp_path / 'live', tmp_path / 'scores')
    assert len(directories) == 4
    assert all(len(json.loads((d / 'pred.json').read_text())) == 1 for d in directories)
    assert all(json.loads((d / 'gold.json').read_text())[0]['conversations'][-1]['content']
               == tasks()[0]['reference_workflow'] for d in directories)


def test_audit_detects_changed_recorded_prompt(tmp_path, setup, monkeypatch):
    monkeypatch.setattr(track.wb, 'load_frozen', lambda data: tasks())
    invoke(tmp_path, setup, Transport(setup))
    assert not track_a_audit.audit(tmp_path / 'live', tmp_path)['errors']
    path = tmp_path / 'live/runs.jsonl'
    rows = [json.loads(s) for s in path.read_text().splitlines()]
    rows[0]['llm_calls'][0]['messages'][0]['content'] = 'changed prompt'
    path.write_text('\n'.join(json.dumps(r) for r in rows))
    assert 'Prompt checksum or repetition mismatch' in track_a_audit.audit(tmp_path / 'live', tmp_path)['errors']
