"""Nov 7 refusal diagnosis: real runtime, recorded responses, no inference."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from tests.test_repair_runtime import DEV, Stub, manual, repair, inject, run
from typedflow.repair.budget import BudgetLimits, RecoveryBudget
from typedflow.repair.controller import RepairController
from typedflow.runtime.agent import run_workflow
from typedflow.runtime.faults import FaultConfig
from typedflow.runtime.errors import RuntimeFailure


@pytest.mark.parametrize('fits', [True, False])
def test_second_request_exact_boundary_uses_profile_reserve(monkeypatch, fits):
    task = DEV[0]
    spec = manual(task)
    bad = repair(spec)
    bad['patch'][0]['value'] = {'ref': 'orders.missing'}
    llm = Stub(bad, repair(spec))
    llm.profile = SimpleNamespace(max_output_tokens=512)
    inject(monkeypatch)
    result = run(task, RepairController(llm, estimator=lambda messages: 100),
                 limits=BudgetLimits(2, 20, 642 if fits else 641))
    assert result.cost['repair_calls'] == (2 if fits else 1)
    assert result.terminal == ('success' if fits else 'abstained')
    preflight = result.cost['recovery_preflights'][-1]
    assert preflight['output_reserve'] == 512 and preflight['input_estimate'] == 100
    assert preflight['remaining_tokens'] == (612 if fits else 611)
    assert preflight['allowed'] is fits
    assert result.cost['recovery_tokens'] == (60 if fits else 30)


@pytest.mark.parametrize('kind', ['producer', 'invented_arg'])
def test_semantic_rejection_preserves_plan_belief_and_faults(monkeypatch, kind):
    task = DEV[0]
    spec = manual(task)
    candidate = deepcopy(spec['transitions'][1]['action'])
    candidate['output_key'] = 'order_list'
    proposal = {'decision': 'patch', 'reason': 'Scripted invalid semantic target', 'patch': [
        {'op': 'replace_action', 'transition_id': 't2', 'action': candidate}]} if kind == 'producer' else {
        'decision': 'patch', 'reason': 'Scripted invented parameter', 'patch': [
            {'op': 'replace_arg', 'transition_id': 't2', 'arg': 'order_list', 'value': {'const': []}}]}
    inject(monkeypatch)
    result = run(task, RepairController(Stub(proposal, proposal), estimator=lambda messages: 1, output_tokens=1))
    assert result.terminal == 'abstained' and result.final_output is None
    assert result.state == 's1' and len(result.spec_versions) == 1
    assert result.spec_versions[0]['spec'] == spec
    assert set(result.belief) == {'input', 'customer'}
    assert result.tool_calls == 2 and not result.final_store['tickets']
    assert all(not d['installed'] for d in result.recovery_decisions)
    assert result.faults_realised[0]['class'] == 'schema_drift' and result.recoverable is True


def test_saved_failure_replays_exactly_and_explains_refusal(tmp_path):
    from tools.replay_dev_records import RecordedLLM
    from typedflow.llm.ollama import OllamaAdapter
    from typedflow.llm.cache import SQLiteCache
    from typedflow.llm.profiles import OllamaProfile
    from typedflow.experiments.model_io import CapturedLLM
    source = Path('results/recovery_followup_20261107/compact-context/drift-approved.json')
    row = json.loads(source.read_text())
    cache = tmp_path / 'copied-cache.sqlite'
    shutil.copyfile(source.parent.with_suffix('.sqlite'), cache)
    def forbidden(*args):
        pytest.fail('Offline diagnosis attempted provider access')
    profile = OllamaProfile.model_validate(row['model_profile'])
    recorded = RecordedLLM(OllamaAdapter(profile, cache=SQLiteCache(cache), offline=True, transport=forbidden))
    recorded.bind(row['llm_calls'])
    llm = CapturedLLM(recorded, profile.model_dump())
    task = DEV[0]
    result = run_workflow(manual(task), task['inputs'], task=task,
                          recovery_controller=RepairController(llm),
                          fault_config=FaultConfig(**{k: row['fault_config'][k] for k in ('task_id','rate','seed','rep')}))
    assert not recorded.unmatched
    assert result.spec_versions == row['runtime']['spec_versions']
    assert result.recovery_decisions == row['runtime']['recovery_decisions']
    assert result.terminal == 'abstained' and result.state == row['runtime']['state'] == 's1'
    assert result.cost['in_tokens'] == 1581 and result.cost['out_tokens'] == 178
    assert all(call['cache_hit'] for call in llm.records)
    assert len(llm.records) == 1 and len(result.cost['recovery_preflights']) == 2
    denied = result.cost['recovery_preflights'][-1]
    assert denied['refusal_reason'] == 'token_cap' and denied['remaining_tokens'] == 2241
    assert denied['estimated_tokens'] > 2241 and denied['output_reserve'] == 512
    (tmp_path / 'diagnosis.json').write_text(json.dumps(result.to_dict(), indent=2))


def test_unknown_usage_is_not_zero_and_preflight_does_not_count_denied_call():
    budget = RecoveryBudget(BudgetLimits())
    budget.begin_call(1)
    budget.record('repair', usage=SimpleNamespace(in_tokens=None, out_tokens=0))
    with pytest.raises(RuntimeFailure, match='allowance exhausted'):
        budget.begin_call(1)
    assert budget.calls[0]['in_tokens'] is None and budget.repair_calls == 1
    assert budget.preflights[-1]['refusal_reason'] == 'unknown_usage'
