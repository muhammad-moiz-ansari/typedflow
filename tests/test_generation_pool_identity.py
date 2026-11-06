import json

import pytest

from typedflow.experiments.conditions import conditions


def test_generation_policy_describes_actual_attempts_and_prompts():
    for condition in conditions('g1', 'qwen35'):
        policy = condition.effective({}, 'test')['generation_policy']
        expected = 'b0_dag.md' if condition.system == 'B0' else f'generate_{condition.representation}.md'
        assert policy['template'] == expected
        if condition.system in ('G1-U2', 'G1-V2'):
            assert policy['format_repair_calls'] == 0
            assert policy['regenerations'] == 1


def test_distinct_dag_prompts_do_not_share_a_plan():
    pytest.importorskip('sherpa_ai')
    from typedflow.catalog import load_domains
    from typedflow.experiments.moiz import InitialPlanPool
    from typedflow.generator.llm_protocol import LLMResult
    class LLM:
        def __init__(self):
            self.messages = []
        def complete(self, messages, purpose, rep=0):
            self.messages.append(messages)
            return LLMResult(json.dumps({'spec_version': 'tfdag/1', 'inputs': {}, 'nodes': [], 'output': {'ref': 'unused'}}))
    llm = LLM()
    pool = InitialPlanPool(llm, {'model': 'stub', 'digest': 'a' * 64}, load_domains(('common', 'crm')))
    task = {'task_id': 'fixture', 'objective': 'Abstain', 'inputs': {}, 'allowed_tools': [], 'output_schema': {}}
    selected = {c.system: c for c in conditions('g1', 'qwen35')}
    first = pool.prepare(task, selected['B0'], 0)
    second = pool.prepare(task, selected['G1-A-dag'], 0)
    assert len(llm.messages) == 2
    assert llm.messages[0] != llm.messages[1]
    assert first['initial_plan_id'] != second['initial_plan_id']
    assert pool.prepare(task, selected['G1-A-dag'], 0)['reused'] is True
    assert len(llm.messages) == 2
