"""Independent resumable R-L baseline runner. Offline and dev-only by default."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess

from typedflow.baselines.langgraph_react import run
from typedflow.catalog import load_domains
from typedflow.experiments.model_io import CapturedLLM, logical_totals
from typedflow.llm.cache import canonical_key, SQLiteCache
from typedflow.llm.ollama import OllamaAdapter
from typedflow.llm.profiles import load_profile
from typedflow.tasks.build_tasks import build_domains

ROOT = Path(__file__).resolve().parents[2]


def source_identity():
    paths = [ROOT / p for p in ('typedflow/eval/rl_run.py', 'typedflow/baselines/langgraph_react.py',
        'typedflow/llm/ollama.py', 'typedflow/llm/cache.py', 'typedflow/runtime/monitor.py',
        'typedflow/runtime/faults.py', 'typedflow/repair/safety.py', 'typedflow/eval/oracle.py',
        'typedflow/llm/profiles.py', 'typedflow/experiments/model_io.py', 'typedflow/repair/budget.py')]
    paths += sorted((ROOT / 'typedflow/catalog').rglob('*.py'))
    paths += sorted((ROOT / 'typedflow/catalog').rglob('*.json'))
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def grid(tasks, profile, out, cache, *, reps=1, rates=(0, .25), offline=True, replay_source=None):
    if not tasks or reps < 1 or len(set(rates)) != len(rates) or any(not 0 <= r <= 1 for r in rates):
        raise ValueError('Invalid R-L grid')
    identity = {'record_version': 'rl/1', 'tasks_sha256': canonical_key(tasks),
        'model_profile': profile.model_dump(), 'sources': source_identity(),
        'framework_versions': {p: importlib.metadata.version(p) for p in
            ('langgraph', 'langgraph-prebuilt', 'langgraph-checkpoint', 'langchain-core')},
        'reps': reps, 'rates': list(rates), 'limits': {'policy_calls': 20, 'tool_calls': 20, 'recursion': 40}}
    out.mkdir(parents=True, exist_ok=True)
    metadata, records = out / 'identity.json', out / 'runs.jsonl'
    if metadata.exists() and json.loads(metadata.read_text()) != identity:
        raise ValueError('R-L resume source/profile/grid differs; use fresh evidence')
    if not metadata.exists():
        if records.exists():
            raise ValueError('Missing R-L identity manifest')
        metadata.write_text(json.dumps(identity, indent=2), encoding='utf-8')
    old = [json.loads(s) for s in records.read_text().splitlines()] if records.exists() else []
    done = {r['run_id'] for r in old}
    planned = {canonical_key([identity, t['task_id'], rate, rep]) for t in tasks for rate in rates for rep in range(reps)}
    if len(done) != len(old) or not done <= planned:
        raise ValueError('Duplicate/incompatible R-L observations')
    cache.parent.mkdir(parents=True, exist_ok=True)
    base = OllamaAdapter(profile, cache=SQLiteCache(cache), offline=offline)
    source_rows = {}
    if replay_source:
        if not offline or json.loads((replay_source / 'identity.json').read_text()) != identity:
            raise ValueError('Recorded replay requires matching identity and offline mode')
        from tools.replay_dev_records import RecordedLLM
        base = RecordedLLM(base)
        source_rows = {r['run_id']: r for r in map(json.loads, (replay_source / 'runs.jsonl').read_text().splitlines())}
    catalog = load_domains(('common', *dict.fromkeys(t['domain'] for t in tasks)))
    with records.open('a', encoding='utf-8', newline='\n') as handle:
        for rep in range(reps):
            for task in tasks:
                for rate in rates:
                    run_id = canonical_key([identity, task['task_id'], rate, rep])
                    if run_id in done:
                        continue
                    original = source_rows.get(run_id)
                    if replay_source:
                        if original is None:
                            raise ValueError('Replay source lacks planned observation')
                        base.bind(original['llm_calls'])
                    llm = CapturedLLM(base, profile.model_dump())
                    result = run(task, catalog, llm, rep=rep, fault_rate=rate)
                    row = {'run_id': run_id, **result, 'llm_calls': llm.records,
                           'usage': logical_totals(llm.records),
                           'evidence_kind': 'recorded_rl_replay' if offline else 'local_rl_run'}
                    row['usage']['llm_calls_by_purpose'] = {'policy': len(llm.records)}
                    if original:
                        for key in ('terminal', 'final_output', 'final_store', 'oracle', 'tool_calls', 'faults_realised',
                                    'experiment_valid', 'error', 'failures'):
                            if canonical_key(row[key]) != canonical_key(original[key]):
                                raise ValueError(f'R-L replay changed {key}')
                        for key in ('in_tokens', 'out_tokens', 'usage_complete'):
                            if row['usage'][key] != original['usage'][key]:
                                raise ValueError('R-L replay changed logical usage')
                        if base.unmatched or any(not c['cache_hit'] for c in llm.records):
                            raise ValueError('R-L replay attempted fresh inference')
                    handle.write(json.dumps(row, allow_nan=False) + '\n')
                    handle.flush()
                    old.append(row)
                    done.add(run_id)
                    print(json.dumps({'completed': len(done), 'planned': len(planned),
                                      'task': task['task_id'], 'rate': rate,
                                      'oracle_pass': row['oracle']['passed']}), flush=True)
    summary = {'rows': len(old), 'planned': len(planned), 'oracle_pass': sum(r['oracle']['passed'] for r in old),
               'provider_or_target_invalid': sum(not r['experiment_valid'] for r in old), 'offline': offline}
    (out / 'manifest.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', type=Path, default=ROOT / 'configs/models.yaml')
    parser.add_argument('--model', default='qwen35')
    parser.add_argument('--split', choices=('dev', 'test'), default='dev')
    parser.add_argument('--allow-unfrozen', action='store_true')
    parser.add_argument('--limit-tasks', type=int)
    parser.add_argument('--reps', type=int, default=1)
    parser.add_argument('--rates', nargs='+', type=float, default=[0, .25])
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--allow-live', action='store_true')
    parser.add_argument('--replay-source', type=Path)
    args = parser.parse_args(argv)
    if args.split == 'test' and not args.allow_unfrozen:
        tags = subprocess.check_output(['git', 'tag', '--points-at', 'HEAD'], text=True).splitlines()
        if 'v1-freeze' not in tags:
            parser.error('Test split requires v1-freeze at HEAD or explicit --allow-unfrozen')
    if args.limit_tasks is not None and args.limit_tasks < 1:
        parser.error('--limit-tasks must be positive')
    built = build_domains(('crm', 'product', 'scheduling'))
    tasks = [t for rows in built.values() for t in [r for r in rows if r['split'] == args.split][:args.limit_tasks]]
    print(json.dumps(grid(tasks, load_profile(args.models, args.model), args.out_dir, args.cache,
        reps=args.reps, rates=args.rates, offline=not args.allow_live, replay_source=args.replay_source)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
