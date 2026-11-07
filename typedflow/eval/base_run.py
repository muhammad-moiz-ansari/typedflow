"""Combined M0/M1/R-L comparison; separate base/1 records, offline by default."""
import argparse
from collections import defaultdict
import csv
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from typedflow.catalog import load_domains
from typedflow.eval import rl_run
from typedflow.eval.oracle import evaluate
from typedflow.llm.cache import canonical_key
from typedflow.llm.profiles import load_profile
from typedflow.repair.budget import BudgetLimits
from typedflow.repair.controller import RepairController
from typedflow.tasks.build_tasks import build_domains

ROOT = Path(__file__).resolve().parents[2]


def sources():
    paths = [Path(__file__)]
    for directory, pattern in [('typedflow/runtime', '*.py'), ('typedflow/compiler', '*.py'),
                               ('typedflow/baselines/manual', '*.json'), ('typedflow/repair', '*.py')]:
        paths += sorted((ROOT / directory).glob(pattern))
    result = rl_run.source_identity()
    result.update({p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    return result


def manual(task, catalog, system, rate, rep):
    from typedflow.runtime.agent import run_workflow
    from typedflow.runtime.faults import FaultConfig
    spec = json.loads((ROOT / f"typedflow/baselines/manual/{task['domain']}_{task['template']}.json").read_text())
    result = run_workflow(spec, task['inputs'], catalog=catalog, task=task,
        fault_config=FaultConfig(task_id=task['task_id'], rate=rate, rep=rep),
        recovery_controller=RepairController(mode='none' if system == 'M0' else 'fixed'),
        budget_limits=BudgetLimits(0, 20, 0))
    verdict = evaluate(task, result.terminal, result.final_output, result.final_store)
    return {'terminal': result.terminal, 'final_output': result.final_output, 'final_store': result.final_store,
        'oracle': asdict(verdict), 'experiment_valid': result.experiment_valid,
        'faults_realised': result.faults_realised, 'faults_rejected': result.faults_rejected,
        'recoverable': result.recoverable, 'tool_calls': result.tool_call_records,
        'llm_calls': [], 'usage_complete': True, 'in_tokens': 0, 'out_tokens': 0,
        'native_runtime': result.to_dict(), 'manual_spec_sha256': canonical_key(spec)}


def report(rows, output):
    groups = defaultdict(list)
    for row in rows:
        groups[(row['system'], row['fault_rate'], row['domain'])].append(row)
    table = []
    for (system, rate, domain), group in sorted(groups.items()):
        eligible = [r for r in group if r['faults_realised'] and r['recoverable'] is True]
        correct = sum(r['oracle']['passed'] for r in group)
        known = all(r['usage_complete'] for r in group)
        calls = [c for r in group for c in r['llm_calls']]
        table.append({'system': system, 'fault_rate': rate, 'domain': domain, 'attempted': len(group),
            'correct': correct, 'task_success_descriptive': correct / len(group),
            'invalid': sum(not r['experiment_valid'] for r in group),
            'eligible_faulted_runs': len(eligible),
            'conditional_recovery_descriptive': sum(r['oracle']['passed'] for r in eligible) / len(eligible) if eligible else None,
            'tool_calls': sum(len(r['tool_calls']) for r in group),
            'policy_calls': sum(len(r['llm_calls']) for r in group),
            'mean_in_tokens': sum(r['in_tokens'] for r in group) / len(group) if known else None,
            'mean_out_tokens': sum(r['out_tokens'] for r in group) / len(group) if known else None,
            'observed_in_tokens': sum(c['in_tokens'] for c in calls if type(c['in_tokens']) is int),
            'observed_out_tokens': sum(c['out_tokens'] for c in calls if type(c['out_tokens']) is int),
            'fresh_model_calls': sum(not c['cache_hit'] for c in calls),
            'api_charges_usd': 0,
            'unknown_usage_rows': sum(not r['usage_complete'] for r in group)})
    with (output / 'summary.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    summary = {'rows': len(rows), 'invalid': sum(not r['experiment_valid'] for r in rows),
        'status': 'reporting_blocked' if any(not r['experiment_valid'] for r in rows) else 'descriptive_complete',
        'groups': table, 'note': 'All attempts retained. Dev/one-rep results are descriptive; no confirmatory test. Manual graphs are not model-generated plans.'}
    (output / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    return summary


def grid(tasks, profile, output, cache, *, reps=1, rates=(0., .25), offline=True, rl_source=None,
         systems=('M0', 'M1', 'R-L')):
    if (not tasks or reps < 1 or not rates or len(set(rates)) != len(rates)
            or any(not 0 <= rate <= 1 for rate in rates) or not systems
            or len(set(systems)) != len(systems) or set(systems) - {'M0', 'M1', 'R-L'}
            or len({t['task_id'] for t in tasks}) != len(tasks)):
        raise ValueError('Invalid base grid')
    from typedflow.eval.run import collect_provenance
    provenance = collect_provenance()
    identity = {'record_version': 'base/1', 'tasks_sha256': canonical_key(tasks), 'sources': sources(),
        'sherpa_pin': provenance['sherpa_sha'], 'sherpa_source_sha256': provenance['sherpa_source_sha256'],
        'profile': profile.model_dump(), 'systems': list(systems), 'rates': list(rates), 'reps': reps,
        'policies': {'M0': 'manual/no recovery', 'M1': 'manual/fixed retry-fallback',
                     'R-L': 'langgraph/json-policy-bridge-v1'}, 'tool_cap': 20}
    output.mkdir(parents=True, exist_ok=True)
    meta, path = output / 'identity.json', output / 'runs.jsonl'
    if meta.exists() and json.loads(meta.read_text()) != identity:
        raise ValueError('Base resume source/settings differ; choose fresh output')
    if not meta.exists():
        if path.exists():
            raise ValueError('Missing base identity')
        meta.write_text(json.dumps(identity, indent=2), encoding='utf-8')
    rows = [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
    planned = {canonical_key([identity, t['task_id'], system, rate, rep])
               for t in tasks for system in systems for rate in rates for rep in range(reps)}
    done = {r['run_id'] for r in rows}
    if len(done) != len(rows) or not done <= planned:
        raise ValueError('Incompatible/duplicate base records')
    rl_rows = {}
    if 'R-L' in systems:
        rl_run.grid(tasks, profile, output / 'rl-source', cache, reps=reps, rates=rates,
                    offline=offline, replay_source=rl_source)
        rl_rows = {(r['task_id'], r['fault_rate'], r['rep']): r for r in
                   map(json.loads, (output / 'rl-source/runs.jsonl').read_text().splitlines())}
    catalog = load_domains(('common', *dict.fromkeys(t['domain'] for t in tasks)))
    with path.open('a', encoding='utf-8', newline='\n') as handle:
        for rep in range(reps):
            for task in tasks:
                for rate in rates:
                    for system in systems:
                        run_id = canonical_key([identity, task['task_id'], system, rate, rep])
                        if run_id in done:
                            continue
                        if system == 'R-L':
                            original = rl_rows[(task['task_id'], rate, rep)]
                            events = original['faults_realised']
                            value = {key: original[key] for key in ('terminal', 'final_output', 'final_store',
                                'oracle', 'experiment_valid', 'faults_realised', 'faults_rejected', 'tool_calls', 'llm_calls')}
                            value.update(source_run_id=original['run_id'], native_rl=original,
                                recoverable=(all(e['recoverable'] for e in events)
                                    if events and not original['faults_rejected'] else None),
                                usage_complete=original['usage']['usage_complete'],
                                in_tokens=original['usage']['in_tokens'] if original['usage']['usage_complete'] else None,
                                out_tokens=original['usage']['out_tokens'] if original['usage']['usage_complete'] else None)
                        else:
                            value = manual(task, catalog, system, rate, rep)
                        row = {'run_id': run_id, 'task_id': task['task_id'], 'task_sha256': canonical_key(task),
                            'system': system, 'domain': task['domain'], 'split': task['split'], 'rep': rep,
                            'fault_rate': rate, 'decoding_seed': profile.seed_base + rep,
                            'evidence_kind': 'base_dev' if task['split'] == 'dev' else 'base_evaluation', **value}
                        handle.write(json.dumps(row, allow_nan=False) + '\n')
                        handle.flush()
                        rows.append(row)
                        done.add(run_id)
    return report(rows, output)


def compare(source, replay):
    def read(directory):
        return {r['run_id']: r for r in map(json.loads, (directory / 'runs.jsonl').read_text().splitlines())}
    original, repeated = read(source), read(replay)
    if original.keys() != repeated.keys():
        raise ValueError('Base replay identities differ')
    for key, row in original.items():
        other = repeated[key]
        for field in ('terminal', 'final_output', 'final_store', 'oracle', 'experiment_valid',
                      'faults_realised', 'faults_rejected', 'recoverable', 'tool_calls', 'in_tokens', 'out_tokens'):
            if canonical_key(row[field]) != canonical_key(other[field]):
                raise ValueError(f'Base replay changed {field}')
        if row['system'] != 'R-L':
            for field in ('spec_versions', 'recovery_decisions'):
                if row['native_runtime'][field] != other['native_runtime'][field]:
                    raise ValueError(f'Manual replay changed {field}')
        if any(not c['cache_hit'] for c in other['llm_calls']):
            raise ValueError('Base replay made a fresh inference call')
    return {'identical_observations': len(original), 'fresh_inference_tokens': 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', type=Path, default=ROOT / 'configs/models.yaml')
    parser.add_argument('--model', default='qwen35')
    parser.add_argument('--split', choices=('dev', 'test'), default='dev')
    parser.add_argument('--allow-unfrozen', action='store_true')
    parser.add_argument('--limit-tasks', type=int)
    parser.add_argument('--reps', type=int, default=1)
    parser.add_argument('--rates', type=float, nargs='+', default=[0., .25])
    parser.add_argument('--systems', choices=('M0', 'M1', 'R-L'), nargs='+', default=['M0', 'M1', 'R-L'])
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--rl-source', type=Path)
    parser.add_argument('--allow-live', action='store_true')
    parser.add_argument('--compare-source', type=Path)
    args = parser.parse_args(argv)
    if args.split == 'test' and not args.allow_unfrozen:
        from typedflow.eval.run import frozen
        if not frozen():
            parser.error('Test split requires v1-freeze at HEAD or explicit --allow-unfrozen')
    if args.limit_tasks is not None and args.limit_tasks < 1:
        parser.error('--limit-tasks must be positive')
    built = build_domains(('crm', 'product', 'scheduling'))
    tasks = [t for values in built.values() for t in [r for r in values if r['split'] == args.split][:args.limit_tasks]]
    result = grid(tasks, load_profile(args.models, args.model), args.out_dir, args.cache,
        reps=args.reps, rates=args.rates, offline=not args.allow_live, rl_source=args.rl_source, systems=args.systems)
    print(json.dumps({'rows': result['rows'], 'invalid': result['invalid'], 'status': result['status']}))
    if args.compare_source:
        checked = compare(args.compare_source, args.out_dir)
        (args.out_dir / 'replay-comparison.json').write_text(json.dumps(checked, indent=2), encoding='utf-8')
        print(json.dumps(checked))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
