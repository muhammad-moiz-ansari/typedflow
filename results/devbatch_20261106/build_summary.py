from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics

p = Path('results/devbatch_20261106')
names = ['g1-qwen35-verified-replay', 'g1-qwen3-8192-verified-replay',
         'g2-qwen35', 'g3-qwen35', 'abl-qwen35', 'g2x-qwen3-8192']
summary = {}
for name in names:
    rows = [json.loads(s) for s in (p/name/'runs.jsonl').read_text().splitlines()]
    conditions = {}
    for cid in dict.fromkeys(r['condition_id'] for r in rows):
        rs = [r for r in rows if r['condition_id'] == cid]
        eligible = [r for r in rs if r['faults_realised'] and r['recoverable']]
        conditions[cid] = {'system': rs[0]['system'], 'rate': rs[0]['fault_rate'],
            'budgets': rs[0]['condition']['budgets'], 'runs': len(rs),
            'oracle_pass': sum(r['outcome']['oracle_pass'] for r in rs),
            'provider_invalid': sum(not r['experiment_valid'] for r in rs),
            'faulted_runs': sum(bool(r['faults_realised']) for r in rs),
            'recoverable_faulted_runs': len(eligible),
            'recovered_successes': sum(r['outcome']['oracle_pass'] for r in eligible),
            'recovery_decisions': dict(Counter(d['decision'] for r in rs for d in r['recovery_decisions']))}
    summary[name] = {'rows': len(rows), 'conditions': conditions,
        'end_reasons': dict(Counter(r['outcome']['end_reason'] for r in rows)),
        'provider_invalid': sum(not r['experiment_valid'] for r in rows),
        'new_inference_tokens': sum(r['cost']['inference_in_tokens']+r['cost']['inference_out_tokens'] for r in rows)}
    print(name, 'rows=', len(rows), 'invalid=', summary[name]['provider_invalid'])
    if name.startswith('g1'):
        print([(v['system'], v['oracle_pass'], v['provider_invalid']) for v in conditions.values()])
    else:
        print('faulted/recovery decisions:', sum(c['faulted_runs'] for c in conditions.values()),
              dict(Counter(d['decision'] for r in rows for d in r['recovery_decisions'])))

timings = {}
for name in ['full-g1-qwen35', 'g1-qwen3-8192-corrected']:
    rows = [json.loads(s) for s in (p/name/'runs.jsonl').read_text().splitlines()]
    if name == 'g1-qwen3-8192-corrected':
        # Include the earlier live calls that populated this profile's cache.
        rows += [json.loads(s) for s in (p/'full-g1-qwen3-8192/runs.jsonl').read_text().splitlines()]
    fresh = [c for r in rows for c in r['llm_calls'] if not c['cache_hit']]
    known = [c['latency_ms']/1000 for c in fresh if c['latency_ms'] is not None]
    seconds = sum(known)
    timings[name] = {'recorded_fresh_calls': len(fresh), 'latency_known_calls': len(known),
        'mean_request_seconds': statistics.mean(known), 'median_request_seconds': statistics.median(known),
        'recorded_request_seconds': seconds,
        'g1_60_tasks_3_reps_request_hours_lower_scenario': 12*seconds/3600,
        'g1_60_tasks_3_reps_request_plus_20s_pacing_hours_scenario':12*(seconds+len(fresh)*20)/3600,
        'qualification':'Dev extrapolation only; excludes unrecorded interrupted calls, initial cooling and changed model/failure distributions. Not a frozen-grid duration estimate.'}
    print('timing',name,timings[name])
summary['timings'] = timings
(p/'batch-summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
