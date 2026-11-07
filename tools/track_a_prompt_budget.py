"""Estimate official prompt fit without inference or truncation; estimates only."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from typedflow.eval import track_a, worfbench


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--models', type=Path, default=track_a.ROOT / 'configs/models.yaml')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.models.read_text(encoding='utf-8-sig'))
    rows = []
    for task in worfbench.load_frozen(track_a.ROOT / 'typedflow-baseline/data/worfbench'):
        messages = worfbench.official_messages(task, args.upstream)
        chars = sum(len(m['content']) for m in messages)
        rows.append({'task_id': task['id'], 'family': task['family'], 'source': task['source'],
                     'prompt_chars': chars, 'estimated_tokens': math.ceil(chars / 3) + 64 * len(messages)})
    profiles = {}
    for name, profile in config['models'].items():
        room = profile['num_ctx'] - profile['max_output_tokens']
        risky = [r for r in rows if r['estimated_tokens'] > room]
        profiles[name] = {'context': profile['num_ctx'], 'output_reserve': profile['max_output_tokens'],
                          'estimated_over_reserved_context': len(risky),
                          'families': dict(Counter(r['family'] for r in risky))}
    track_a.write_json(args.out, {'note': 'Conservative character-based estimates, not observed token counts. No inference or truncation. S1 regeneration requires additional headroom.',
        'chars_per_token': 3, 'message_allowance_tokens': 64, 'tasks': rows, 'profiles': profiles})
    print(json.dumps({'tasks': len(rows), 'profiles': profiles,
                      'max_prompt_chars': max(r['prompt_chars'] for r in rows)}))


if __name__ == '__main__':
    main()
