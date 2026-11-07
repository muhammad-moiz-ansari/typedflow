from pathlib import Path
import runpy

import pytest

from typedflow.experiments.conditions import fingerprint
from typedflow.experiments.model_io import CapturedLLM, logical_totals
from typedflow.llm.cache import OfflineCacheMiss, SQLiteCache
from typedflow.llm.ollama import OllamaAdapter, OllamaError
from typedflow.llm.profiles import load_profile

ROOT = Path(__file__).parents[1]
RecordedLLM = runpy.run_path(str(ROOT / 'tools/replay_dev_records.py'))['RecordedLLM']


def adapter(tmp_path):
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    def forbidden(*args):
        raise AssertionError('Offline replay must not call the provider')
    return OllamaAdapter(profile, cache=SQLiteCache(tmp_path / 'cache.sqlite'), offline=True, transport=forbidden)


@pytest.mark.parametrize('counts', [(100, 1500), (None, None)])
def test_recorded_errors_preserve_logical_usage_without_new_inference(tmp_path, counts):
    base = adapter(tmp_path)
    replay = RecordedLLM(base)
    messages = [{'role': 'user', 'content': 'recorded request'}]
    frame = {'purpose': 'generate', 'rep': 0, 'messages': messages,
             'messages_sha256': fingerprint(messages), 'error': 'recorded provider failure',
             'in_tokens': counts[0], 'out_tokens': counts[1], 'latency_ms': 123.0}
    replay.bind([frame])
    captured = CapturedLLM(replay, base.profile.model_dump())
    with pytest.raises(OllamaError, match='recorded provider failure'):
        captured.complete(messages, 'generate')
    assert captured.records[0]['in_tokens'] == counts[0]
    assert captured.records[0]['out_tokens'] == counts[1]
    assert captured.records[0]['cache_hit'] is True
    totals = logical_totals(captured.records)
    assert totals['inference_in_tokens'] == totals['inference_out_tokens'] == 0
    assert totals['usage_complete'] is (counts[0] is not None)


def test_unrecorded_request_is_an_explicit_miss(tmp_path):
    replay = RecordedLLM(adapter(tmp_path))
    replay.bind([])
    with pytest.raises(OfflineCacheMiss):
        replay.complete([{'role': 'user', 'content': 'unseen request'}], 'generate')
    assert replay.unmatched


def test_replay_refuses_bad_source_hash(tmp_path):
    replay = RecordedLLM(adapter(tmp_path))
    with pytest.raises(ValueError, match='hash differs'):
        replay.bind([{'messages': [], 'messages_sha256': 'incorrect'}])
