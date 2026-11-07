import json
from pathlib import Path

import pytest

pytest.importorskip('langgraph', reason='Optional pinned R-L dependency')
from typedflow.eval import rl_run
from typedflow.llm.ollama import OllamaAdapter
from typedflow.llm.profiles import load_profile

ROOT = Path(__file__).resolve().parents[1]


def test_rl_resume_cache_replay_and_no_oracle_in_model_request(tmp_path, monkeypatch):
    task = json.loads(Path('data/tasks/crm/dev.jsonl').read_text().splitlines()[0])
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    calls = []
    def transport(path, payload):
        if path == '/api/version':
            return {'version': profile.ollama_version}
        if path == '/api/tags':
            return {'models': [{'name': profile.model, 'digest': profile.digest,
                                'details': {'quantization_level': profile.quantization}}]}
        calls.append(payload)
        return {'model': profile.model, 'done': True, 'done_reason': 'stop',
                'message': {'content': json.dumps({'final': {'terminal': 'success', 'output': {'count': 4}}})},
                'prompt_eval_count': 10, 'eval_count': 5}
    monkeypatch.setattr(rl_run, 'OllamaAdapter', lambda p, **kwargs: OllamaAdapter(p, transport=transport, **kwargs))
    out, cache = tmp_path / 'live', tmp_path / 'calls.sqlite'
    result = rl_run.grid([task], profile, out, cache, offline=False)
    assert result['rows'] == 2 and result['oracle_pass'] == 2
    assert len(calls) == 1  # identical first policy request shared through cache
    assert rl_run.grid([task], profile, out, cache, offline=False)['rows'] == 2
    assert len(calls) == 1
    replay = rl_run.grid([task], profile, tmp_path / 'replay', cache, replay_source=out)
    assert replay['oracle_pass'] == 2 and len(calls) == 1
    rows = [json.loads(s) for s in (tmp_path / 'replay/runs.jsonl').read_text().splitlines()]
    assert all(r['usage']['inference_in_tokens'] == 0 for r in rows)
    assert all(r['usage']['llm_calls_by_purpose'] == {'policy': 1} for r in rows)
    altered = profile.model_copy(update={'max_output_tokens': profile.max_output_tokens + 1})
    with pytest.raises(ValueError, match='R-L resume source/profile/grid differs'):
        rl_run.grid([task], altered, out, cache, offline=False)


def test_failed_provider_calls_replay_with_unknown_usage_and_no_network(tmp_path, monkeypatch):
    task = json.loads(Path('data/tasks/crm/dev.jsonl').read_text().splitlines()[0])
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    calls = []
    def unavailable(path, payload):
        calls.append(path)
        raise OSError('controlled provider outage')
    monkeypatch.setattr(rl_run, 'OllamaAdapter', lambda p, **kwargs: OllamaAdapter(p, transport=unavailable, **kwargs))
    cache, out = tmp_path / 'failed.sqlite', tmp_path / 'live'
    result = rl_run.grid([task], profile, out, cache, offline=False)
    assert result['provider_or_target_invalid'] == 2
    count = len(calls)
    repeated = rl_run.grid([task], profile, tmp_path / 'replay', cache, replay_source=out)
    assert repeated['provider_or_target_invalid'] == 2 and len(calls) == count
    rows = [json.loads(s) for s in (tmp_path / 'replay/runs.jsonl').read_text().splitlines()]
    assert all(not r['usage']['usage_complete'] for r in rows)
    assert all(c['cache_hit'] for r in rows for c in r['llm_calls'])
