import json
from pathlib import Path

import pytest

pytest.importorskip('langgraph', reason='Optional pinned R-L dependency')
from typedflow.baselines.langgraph_react import run
from typedflow.catalog import load_domains
from typedflow.generator.llm_protocol import LLMResult


TASK = json.loads(Path('data/tasks/crm/dev.jsonl').read_text().splitlines()[0])


class Policy:
    def __init__(self, decisions):
        self.decisions = iter(decisions)
        self.calls = []

    def complete(self, messages, purpose, rep=0):
        assert purpose == 'policy'
        assert 'ORACLE_SECRET_NEVER_SEND' not in json.dumps(messages)
        self.calls.append((messages, rep))
        decision = next(self.decisions)
        return LLMResult(json.dumps(decision), 10, 5, 1)


def call(name, **args):
    return {'tool_calls': [{'name': name, 'args': args}]}


def final():
    return {'final': {'terminal': 'success', 'output': {'count': 4}}}


def test_real_langgraph_tool_loop_and_oracle_isolation():
    task = dict(TASK, expected={'type': 'answer', 'value': {'count': 'ORACLE_SECRET_NEVER_SEND'}})
    llm = Policy([call('get_customer', email=TASK['inputs']['email']), final()])
    result = run(task, load_domains(('common', 'crm')), llm, rep=2)
    assert result['terminal'] == 'success' and result['final_output'] == {'count': 4}
    assert not result['oracle']['passed']  # final is judged, never supplied by the oracle
    assert len(result['tool_calls']) == 1
    assert len(result['policy_responses']) == 2
    assert all(rep == 2 for _, rep in llm.calls)
    assert result['framework'] == 'langgraph.create_react_agent/v1'
    names = {t['name'] for t in json.loads(llm.calls[0][0][-1]['content'])['tools']}
    assert 'list_orders_backup' in names and 'lookup_customer_backup' in names


def test_fault_observation_reaches_agent_and_retry_uses_shared_schedule(monkeypatch):
    monkeypatch.setattr('typedflow.runtime.faults.scheduled_fault',
                        lambda config, tool, k: 'timeout' if tool == 'get_customer' and k == 1 else None)
    llm = Policy([call('get_customer', email=TASK['inputs']['email']),
                  call('get_customer', email=TASK['inputs']['email']), final()])
    result = run(TASK, load_domains(('common', 'crm')), llm, fault_rate=.25)
    assert result['oracle']['passed']
    assert len(result['tool_calls']) == 2 and len(result['faults_realised']) == 1
    assert result['faults_realised'][0]['class'] == 'timeout'
    assert 'tool_timeout' in llm.calls[1][0][-1]['content']


def test_serial_tool_cap_stops_multi_call_batch_before_extra_side_effects():
    batch = {'tool_calls': [{'name': 'get_customer', 'args': {'email': TASK['inputs']['email']}} for _ in range(3)]}
    llm = Policy([batch, final()])
    result = run(TASK, load_domains(('common', 'crm')), llm, tool_limit=1)
    assert len(result['tool_calls']) == 1
    assert result['terminal'] == 'abstained' and result['final_output'] is None
    assert len(llm.calls) == 1


def test_store_resets_between_runs_and_policy_call_cap_is_enforced():
    from typedflow.catalog import store
    store.STORE['tickets']['unexpected'] = {'id': 'old'}
    llm = Policy([call('get_customer', email=TASK['inputs']['email'])])
    result = run(TASK, load_domains(('common', 'crm')), llm, policy_limit=1)
    assert result['final_store'] == {'tickets': {}, 'meetings': {}}
    assert result['terminal'] == 'abstained' and len(llm.calls) == 1


@pytest.mark.parametrize('domain', ['crm', 'product', 'scheduling'])
def test_each_domain_executes_registered_tool_in_actual_langgraph(domain):
    task = json.loads(Path(f'data/tasks/{domain}/dev.jsonl').read_text().splitlines()[0])
    fixture = json.loads(Path(f"typedflow/baselines/manual/{domain}_{task['template']}.json").read_text())
    action = fixture['transitions'][0]['action']
    args = {name: value['const'] if 'const' in value else task['inputs'][value['ref'].split('.')[1]]
            for name, value in action['args'].items()}
    # A scripted final is only a framework control, never live-model evidence.
    llm = Policy([call(action['tool'], **args),
                  {'final': {'terminal': 'success', 'output': task['expected']['value']}}])
    result = run(task, load_domains(('common', domain)), llm)
    assert result['tool_calls'][0]['tool'] == action['tool']
    assert result['oracle']['passed'] and len(result['policy_responses']) == 2


def test_offline_miss_is_not_recorded_as_model_failure():
    from typedflow.llm.cache import OfflineCacheMiss
    class Missing:
        def complete(self, *args):
            raise OfflineCacheMiss('no recorded call')
    with pytest.raises(OfflineCacheMiss):
        run(TASK, load_domains(('common', 'crm')), Missing())


def test_drift_exposes_actual_observation_and_live_contract_without_fixed_repair(monkeypatch):
    monkeypatch.setattr('typedflow.runtime.faults.scheduled_fault',
                        lambda config, tool, k: 'schema_drift' if tool == 'list_orders' else None)
    llm = Policy([call('list_orders', customer_id='C-1007'), final()])
    result = run(TASK, load_domains(('common', 'crm')), llm, fault_rate=.25)
    transcript = json.loads(llm.calls[1][0][-1]['content'])['transcript']
    observation = json.loads(transcript[-1]['content'])
    assert observation['error'] == 'schema_drift'
    assert 'order_list' in observation['observation']['observed_output']
    assert 'order_list' in observation['observation']['live_schema']['properties']
    assert len(result['tool_calls']) == 1  # model's final, no hidden fixed retry


def test_changed_completed_write_is_refused_before_second_write():
    task = dict(TASK, allowed_tools=['create_ticket'])
    first = {'customer_id': 'C-1007', 'category': 'delivery', 'priority': 'normal'}
    second = dict(first, priority='high')
    llm = Policy([call('create_ticket', **first), call('create_ticket', **second), final()])
    result = run(task, load_domains(('common', 'crm')), llm)
    assert result['terminal'] == 'abstained' and len(llm.calls) == 2
    assert len(result['tool_calls']) == 1
    assert len(result['final_store']['tickets']) == 1
    assert result['failures'][-1]['class'] == 'unsafe_replay'
