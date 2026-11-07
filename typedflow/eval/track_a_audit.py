"""Audit the independent Track A run contract and exact offline replay outcomes."""
import argparse
import json
from pathlib import Path

from typedflow.eval import track_a, worfbench
from typedflow.llm.cache import canonical_key


def audit(directory, data):
    identity = json.loads((directory / 'identity.json').read_text())
    rows = [json.loads(s) for s in (directory / 'runs.jsonl').read_text(encoding='utf-8').splitlines()]
    tasks = [t for t in worfbench.load_frozen(data) if t['id'] in identity['task_ids']]
    errors = []
    if canonical_key(tasks) != identity['task_sha256']:
        errors.append('Task content/order checksum differs')
    seen = set()
    by_id = {t['id']: t for t in tasks}
    for row in rows:
        run_id = canonical_key([identity, row['task_id'], row['system'], row['rep']])
        if row['run_id'] != run_id or run_id in seen:
            errors.append('Duplicate or inconsistent run identity')
        seen.add(run_id)
        if (row['task_id'] not in by_id or row['system'] not in identity['systems']
                or not 0 <= row['rep'] < identity['reps']):
            errors.append('Observation outside planned grid')
        if row['decoding_seed'] != identity['model_profile']['seed_base'] + row['rep']:
            errors.append('Wrong independent repetition seed')
        for call in row['llm_calls']:
            if call['messages_sha256'] != canonical_key(call['messages']) or call['rep'] != row['rep']:
                errors.append('Prompt checksum or repetition mismatch')
            usage = call['usage']
            if any(usage.get(k) is not None and (type(usage[k]) is not int or usage[k] < 0)
                   for k in ('in_tokens', 'out_tokens')):
                errors.append('Invalid token count')
        if row['experiment_valid']:
            if row['error'] or any(c['error'] for c in row['llm_calls']):
                errors.append('Provider failure declared experiment-valid')
            if not row['llm_calls'] or row['workflow'] != row['llm_calls'][-1]['response_text']:
                errors.append('Final response mismatch')
            issues = row['attempts'][-1]['issues']
            if row['structurally_valid'] != (not issues):
                errors.append('Structural status differs from recorded validation')
    expected = len(tasks) * len(identity['systems']) * identity['reps']
    return {'rows': len(rows), 'expected_rows': expected, 'complete': len(rows) == expected,
            'errors': errors, 'provider_invalid': sum(not r['experiment_valid'] for r in rows)}


def compare(source, replay):
    def rows(path):
        return {r['run_id']: r for r in map(json.loads, (path / 'runs.jsonl').read_text(encoding='utf-8').splitlines())}
    original, repeated = rows(source), rows(replay)
    if original.keys() != repeated.keys():
        raise ValueError('Replay observation identities differ')
    for key, row in original.items():
        other = repeated[key]
        for field in ('workflow', 'structurally_valid', 'experiment_valid', 'error', 'usage_complete'):
            if row[field] != other[field]:
                raise ValueError(f'Replay changed {field}')
        first, second = row['llm_calls'], other['llm_calls']
        if len(first) != len(second):
            raise ValueError('Replay call count differs')
        for a, b in zip(first, second):
            for field in ('purpose', 'rep', 'messages_sha256', 'response_text', 'error'):
                if a[field] != b[field]:
                    raise ValueError(f'Replay call changed {field}')
            for field in ('in_tokens', 'out_tokens'):
                if a['usage'][field] != b['usage'][field]:
                    raise ValueError('Replay logical usage differs')
            if not b['usage']['cache_hit']:
                raise ValueError('Replay performed a fresh call')
    return {'identical_observations': len(original), 'fresh_inference_tokens': 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--data', type=Path, default=track_a.ROOT / 'typedflow-baseline/data/worfbench')
    parser.add_argument('--compare-source', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    result = audit(args.directory, args.data)
    if args.compare_source:
        result['replay'] = compare(args.compare_source, args.directory)
    if args.out:
        track_a.write_json(args.out, result)
    print(json.dumps(result))
    return 1 if result['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
