"""Bounded acceptance preparation; scripted providers and offline evidence only."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from tools.live_dev_acceptance import main, source_provider, verify_source, schedule
from typedflow.experiments.conditions import fingerprint
from typedflow.llm.cache import OfflineCacheMiss
from typedflow.llm.profiles import OllamaProfile
from typedflow.repair.budget import BudgetLimits

SOURCE = Path('results/recovery_followup_20261107/compact-context')


def test_unrecorded_replan_cannot_fall_back_to_a_cached_response():
    class Base:
        offline = True
        profile = None
        def complete(self, *args):
            pytest.fail('Unrecorded request reached cache/provider')
    provider = source_provider(Base(), [])
    with pytest.raises(OfflineCacheMiss, match='absent from source'):
        provider.complete([{'role': 'user', 'content': 'replan'}], 'replan')
    assert provider.unmatched


def test_matching_recorded_replan_uses_original_usage():
    from typedflow.generator.llm_protocol import LLMResult
    row = json.loads((SOURCE / 'drift-approved.json').read_text())
    frame = deepcopy(row['llm_calls'][0])
    frame['purpose'] = 'replan'  # scripted contract check, not live replan evidence
    class Base:
        offline = True
        profile = OllamaProfile.model_validate(row['model_profile'])
        def complete(self, messages, purpose, rep):
            return LLMResult('{}')
    provider = source_provider(Base(), [frame])
    result = provider.complete(frame['messages'], 'replan', frame['rep'])
    assert result.usage.in_tokens == frame['in_tokens'] and result.usage.cache_hit
    assert not any(provider.frames.values())


@pytest.mark.parametrize('field', ['task_id','model_profile','budget','fault_config','case'])
def test_source_mismatch_rejected(field):
    row = json.loads((SOURCE / 'drift-approved.json').read_text())
    profile = OllamaProfile.model_validate(row['model_profile'])
    task = json.loads(Path('data/tasks/crm/dev.jsonl').read_text().splitlines()[0])
    spec = json.loads(Path('typedflow/baselines/manual/crm_order_count.json').read_text())
    row[field] = None
    with pytest.raises(ValueError, match='differs'):
        verify_source(row, 'drift-approved', task, spec, profile,
                      schedule(task['task_id'], 'schema_drift'), BudgetLimits())


def test_default_refuses_live_and_offline_missing_cache_is_not_created(tmp_path):
    cache, output = tmp_path/'missing.sqlite', tmp_path/'output'
    common = ['--cache',str(cache),'--out-dir',str(output)]
    with pytest.raises(SystemExit):
        main(common)
    with pytest.raises(SystemExit):
        main([*common,'--offline'])
    assert not cache.exists() and not output.exists()


def test_all_five_live_derived_cases_replay_without_provider_access(tmp_path, monkeypatch):
    from typedflow.llm.ollama import OllamaAdapter
    monkeypatch.setattr(OllamaAdapter, '_verify_identity', lambda self: pytest.fail('Provider access'))
    row = json.loads((SOURCE/'drift-approved.json').read_text())
    config = json.loads(Path('configs/models.yaml').read_text())
    config['models']['qwen35'] = row['model_profile']
    models = tmp_path/'source-profile.json'
    models.write_text(json.dumps(config))
    cache = tmp_path/'cache.sqlite'
    shutil.copyfile(SOURCE.with_suffix('.sqlite'), cache)
    output = tmp_path/'replay'
    main(['--offline','--source',str(SOURCE),'--cache',str(cache),'--models',str(models),
          '--model','qwen35','--out-dir',str(output)])
    summary = json.loads((output/'summary.json').read_text())
    assert len(summary) == 5
    assert {r['case'] for r in summary if r['acceptance_pass']} == {'retry','fallback','budget-zero'}
    for case in summary:
        replay = json.loads((output/f"{case['case']}.json").read_text())
        assert replay['replay_verified'] and replay['split']=='dev'
        assert replay['usage']['inference_in_tokens']==0
        assert replay['usage']['inference_out_tokens']==0
    with pytest.raises(SystemExit):
        main(['--offline','--cache',str(cache),'--out-dir',str(output)])
