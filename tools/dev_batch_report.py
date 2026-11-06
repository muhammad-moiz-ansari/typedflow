"""Summarise dev evidence without selecting plans or making model calls."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def report(folder):
    from typedflow.catalog import load_domains
    from typedflow.tasks.build_tasks import build_domains
    from typedflow.validator import tfsm, tfdag
    tasks = {t['task_id']: t for group in build_domains(['crm', 'product', 'scheduling']).values()
             for t in group if t['split'] == 'dev'}
    catalog = load_domains(('common', 'crm', 'product', 'scheduling'))
    rows = [json.loads(line) for line in (folder / 'runs.jsonl').read_text().splitlines() if line.strip()]
    groups = defaultdict(lambda: {'runs': 0, 'initial_contract_valid': 0, 'final_contract_valid': 0,
                                  'executed': 0, 'oracle_pass': 0, 'invalid_experiment': 0})
    end_reasons = defaultdict(int)
    faults = defaultdict(int)
    purposes = defaultdict(lambda: {'fresh_calls': 0, 'cached_calls': 0, 'known_latency_calls': 0,
                                    'latency_ms': 0, 'max_observed_prompt_tokens': 0,
                                    'max_prompt_chars': 0, 'unknown_input_tokens': 0,
                                    'max_observed_input_plus_output': 0,
                                    'logical_calls_above_reserved_input_room': 0})
    for row in rows:
        if row['split'] != 'dev' or row['task_id'] not in tasks:
            raise ValueError('This report accepts dev records only')
        task = tasks[row['task_id']]
        versions = row.get('spec_versions', [])
        first = versions[0].get('spec') if versions else None
        valid = False
        if isinstance(first, dict):
            validator = tfdag if first.get('spec_version') == 'tfdag/1' else tfsm
            valid = validator.validate(first, task, catalog=catalog).valid
        for key in (row['system'], f"{row['system']}/domain/{row['domain']}",
                    f"{row['system']}/template/{row['domain']}/{task['template']}"):
            g = groups[key]
            g['runs'] += 1
            g['initial_contract_valid'] += valid
            g['final_contract_valid'] += row['generation']['contract_valid']
            g['executed'] += row['outcome']['executed']
            g['oracle_pass'] += row['outcome']['oracle_pass']
            g['invalid_experiment'] += not row['experiment_valid']
        end_reasons[row['outcome']['end_reason']] += 1
        for fault in row['faults_realised']:
            faults[fault['class']] += 1
        for call in row['llm_calls']:
            p = purposes[call['purpose']]
            cached = call['cache_hit']
            p['cached_calls' if cached else 'fresh_calls'] += 1
            if call['in_tokens'] is None:
                p['unknown_input_tokens'] += 1
            else:
                p['max_observed_prompt_tokens'] = max(p['max_observed_prompt_tokens'], call['in_tokens'])
                p['logical_calls_above_reserved_input_room'] += (
                    call['in_tokens'] > row['model_profile']['num_ctx'] - row['model_profile']['max_output_tokens'])
            if call['in_tokens'] is not None and call['out_tokens'] is not None:
                p['max_observed_input_plus_output'] = max(
                    p['max_observed_input_plus_output'], call['in_tokens'] + call['out_tokens'])
            p['max_prompt_chars'] = max(p['max_prompt_chars'], sum(len(m['content']) for m in call['messages']))
            if not cached and call['latency_ms'] is not None:
                p['known_latency_calls'] += 1
                p['latency_ms'] += call['latency_ms']
    return {'rows': len(rows), 'groups': dict(groups), 'end_reasons': dict(end_reasons),
            'realised_faults': dict(faults), 'purposes': dict(purposes),
            'note': 'Initial means first recorded candidate (may include permitted format repair), recomputed with unchanged validators. Counts retain provider-invalid rows; these are dev diagnostics, not held-out estimates.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(report(args.folder), indent=2) + '\n', encoding='utf-8')
