"""Descriptive Track A summaries; never substitute structural checks for WorfEval."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from typedflow.eval.track_a import write_json


def summarize(directory, official=None):
    identity = json.loads((directory / 'identity.json').read_text())
    rows = [json.loads(s) for s in (directory / 'runs.jsonl').read_text(encoding='utf-8').splitlines()]
    groups = {}
    for row in rows:
        for key in (row['system'], row['system'] + '/' + row['family']):
            group = groups.setdefault(key, Counter())
            group['attempted'] += 1
            group['provider_invalid'] += not row['experiment_valid']
            group['structurally_valid'] += row['structurally_valid']
            group['regenerated'] += row.get('regenerated', False)
            for call in row['llm_calls']:
                usage = call['usage']
                group['logical_calls'] += 1
                group['fresh_calls'] += not usage['cache_hit']
                for field in ('in_tokens', 'out_tokens'):
                    value = usage.get(field)
                    if type(value) is int:
                        group['logical_' + field] += value
                        if not usage['cache_hit']:
                            group['fresh_' + field] += value
                    else:
                        group['unknown_' + field + '_calls'] += 1
                if not usage['cache_hit'] and usage.get('latency_ms') is not None:
                    group['fresh_latency_ms'] += usage['latency_ms']
                    group['timed_fresh_calls'] += 1
    result = {'model_profile': identity['model_profile'], 'response_mode': identity['response_mode'],
              'tasks': len(identity['task_ids']), 'reps': identity['reps'], 'rows': len(rows),
              'groups': {k: dict(v) for k, v in groups.items()},
              'note': 'Descriptive observations, not held-out superiority or confirmatory statistics. Structural validity is not semantic correctness. Replays are not independent samples.'}
    if official:
        result['official'] = json.loads(official.read_text())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs-dir', type=Path, required=True)
    parser.add_argument('--official', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    write_json(args.out, summarize(args.runs_dir, args.official))
