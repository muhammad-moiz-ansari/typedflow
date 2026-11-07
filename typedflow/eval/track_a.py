"""Resumable, isolated Track A generation/export/official-scoring frontend.

No executable-track runner, runtime, recovery policy or oracle is imported.
Offline by default; text-mode Ollama calls share identical S0/S1 first requests.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from typedflow.eval import worfbench as wb
from typedflow.llm.cache import OfflineCacheMiss, SQLiteCache, canonical_key
from typedflow.llm.ollama import OllamaAdapter, OllamaError
from typedflow.llm.profiles import load_profile

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ('typedflow/eval/track_a.py', 'typedflow/eval/worfbench.py',
           'typedflow/validator/worfbench.py', 'typedflow/llm/ollama.py',
           'typedflow/llm/cache.py', 'typedflow/llm/profiles.py')


def write_json(path: Path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def source_identity():
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in SOURCES}


class TextCalls:
    """Capture actual usage, text, prompts and errors without changing the adapter.

    Failures are kept in the run ledger, never in the successful-response cache.
    Identical failed first calls are shared too, preventing S1 from getting an
    extra first attempt. Replay raises those exact recorded errors without IO.
    """

    def __init__(self, base, failures=None):
        self.base, self.failures = base, failures if failures is not None else {}
        self.records = []

    def complete(self, messages, purpose, rep=0):
        key = canonical_key([messages, purpose, rep])
        frame = {'purpose': purpose, 'rep': rep, 'messages': deepcopy(messages),
                 'messages_sha256': canonical_key(messages), 'response_text': None,
                 'usage': None, 'error': None}
        if key in self.failures:
            frame = deepcopy(self.failures[key])
            frame['usage']['cache_hit'] = True
            self.records.append(frame)
            raise OllamaError(frame['error'])
        count = len(self.base.calls)
        try:
            result = self.base.complete(messages, purpose, rep, mode='text', cache_scope='track-a-v1')
        except OfflineCacheMiss:
            raise
        except Exception as exc:
            usage = self.base.calls[-1] if len(self.base.calls) > count else None
            frame['usage'] = asdict(usage) if usage else {
                'in_tokens': None, 'out_tokens': None, 'latency_ms': None, 'cache_hit': False}
            frame['error'] = str(exc)
            self.records.append(frame)
            self.failures[key] = deepcopy(frame)
            raise
        frame.update(response_text=result.text, usage=asdict(result.usage))
        self.records.append(frame)
        return result


def selected_tasks(data, per_family=None):
    tasks = wb.load_frozen(data)
    if per_family is None:
        return tasks
    if not 1 <= per_family <= 50:
        raise ValueError('per-family must be between 1 and 50')
    seen = Counter()
    selected = []
    for task in tasks:
        seen[task['family']] += 1
        if seen[task['family']] <= per_family:
            selected.append(task)
    return selected


def run(tasks, profile, upstream, cache, output, *, reps=3, systems=('S0', 'S1'),
        offline=True, replay_source=None, transport=None):
    """Persist every observation; refuse incompatible resume and offline misses."""
    wb.verify_upstream(upstream)
    if not tasks or reps < 1 or not systems or set(systems) - {'S0', 'S1'} or len(set(systems)) != len(systems):
        raise ValueError('Expected tasks, positive reps and distinct S0/S1 systems')
    if len({t['id'] for t in tasks}) != len(tasks):
        raise ValueError('Duplicate task IDs')
    identity = {'record_version': 'track-a/1', 'task_sha256': canonical_key(tasks),
                'task_ids': [t['id'] for t in tasks], 'model_profile': profile.model_dump(),
                'response_mode': 'text', 'upstream_sha': wb.UPSTREAM_SHA,
                'sources': source_identity(), 'reps': reps, 'systems': list(systems)}
    output.mkdir(parents=True, exist_ok=True)
    identity_path, rows_path = output / 'identity.json', output / 'runs.jsonl'
    if identity_path.exists():
        if json.loads(identity_path.read_text()) != identity:
            raise ValueError('Resume settings/source/tasks differ; use a fresh output directory')
    elif rows_path.exists():
        raise ValueError('Cannot resume rows without an identity manifest')
    else:
        write_json(identity_path, identity)
    rows = [json.loads(s) for s in rows_path.read_text(encoding='utf-8').splitlines()] if rows_path.exists() else []
    planned = {canonical_key([identity, t['id'], system, rep]) for t in tasks for rep in range(reps) for system in systems}
    done = {r['run_id'] for r in rows}
    if len(done) != len(rows) or not done <= planned:
        raise ValueError('Duplicate or incompatible saved rows')
    failures = {}
    frames = rows
    if replay_source:
        if not offline:
            raise ValueError('Recorded-source replay must be offline')
        if json.loads((replay_source / 'identity.json').read_text()) != identity:
            raise ValueError('Replay identity differs')
        frames += [json.loads(s) for s in (replay_source / 'runs.jsonl').read_text(encoding='utf-8').splitlines()]
    for row in frames:
        for call in row['llm_calls']:
            if call['messages_sha256'] != canonical_key(call['messages']):
                raise ValueError('Recorded prompt checksum differs')
            if call['error']:
                failures[canonical_key([call['messages'], call['purpose'], call['rep']])] = call
    # Do not append replay source observations to the new output's own rows.
    rows = [json.loads(s) for s in rows_path.read_text(encoding='utf-8').splitlines()] if rows_path.exists() else []
    cache.parent.mkdir(parents=True, exist_ok=True)
    adapter = OllamaAdapter(profile, cache=SQLiteCache(cache), offline=offline, transport=transport)
    status = 'running'
    try:
        with rows_path.open('a', encoding='utf-8', newline='\n') as handle:
            for rep in range(reps):
                for task in tasks:
                    for system in systems:
                        run_id = canonical_key([identity, task['id'], system, rep])
                        if run_id in done:
                            continue
                        llm = TextCalls(adapter, failures)
                        row = {'run_id': run_id, 'task_id': task['id'], 'family': task['family'],
                               'system': system, 'rep': rep, 'decoding_seed': profile.seed_base + rep,
                               'experiment_valid': True, 'error': None}
                        try:
                            row.update(wb.generate(task, llm, upstream, system=system, rep=rep))
                        except OfflineCacheMiss:
                            raise
                        except (OllamaError, OSError, ValueError) as exc:
                            row.update(experiment_valid=False, error=str(exc), workflow=None,
                                       structurally_valid=False)
                        row['llm_calls'] = llm.records
                        row['usage_complete'] = all(type(c['usage'].get(k)) is int
                            for c in llm.records for k in ('in_tokens', 'out_tokens'))
                        handle.write(json.dumps(row, allow_nan=False) + '\n')
                        handle.flush()
                        rows.append(row)
                        done.add(run_id)
                        print(json.dumps({'completed': len(done), 'planned': len(planned),
                                          'task': task['id'], 'system': system,
                                          'experiment_valid': row['experiment_valid']}), flush=True)
        status = 'complete' if all(r['experiment_valid'] for r in rows) else 'reporting_blocked'
    finally:
        summary = {'status': status if status != 'running' else 'interrupted', 'rows': len(rows),
                   'planned': len(planned), 'provider_invalid': sum(not r['experiment_valid'] for r in rows),
                   'structurally_valid': sum(r['structurally_valid'] for r in rows),
                   'fresh_calls': sum(not c['usage']['cache_hit'] for r in rows for c in r['llm_calls']),
                   'offline': offline}
        write_json(output / 'manifest.json', summary)
    return summary


def export(data, runs_dir, output):
    identity = json.loads((runs_dir / 'identity.json').read_text())
    tasks = [t for t in wb.load_frozen(data) if t['id'] in identity['task_ids']]
    if canonical_key(tasks) != identity['task_sha256']:
        raise ValueError('Scoring task checksum differs')
    rows = [json.loads(s) for s in (runs_dir / 'runs.jsonl').read_text(encoding='utf-8').splitlines()]
    expected = len(tasks) * len(identity['systems']) * identity['reps']
    if len(rows) != expected or len({r['run_id'] for r in rows}) != expected or any(not r['experiment_valid'] for r in rows):
        raise ValueError('Official scoring blocked: incomplete, duplicate or provider-invalid observations retained')
    directories = []
    for system in identity['systems']:
        for rep in range(identity['reps']):
            condition = [r for r in rows if (r['system'], r['rep']) == (system, rep)]
            directory = output / f'{system}-rep{rep}'
            wb.export_official_inputs(tasks, condition, directory)
            directories.append(directory)
    return directories


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    generation = sub.add_parser('run')
    generation.add_argument('--upstream', type=Path, required=True)
    generation.add_argument('--data', type=Path, default=ROOT / 'typedflow-baseline/data/worfbench')
    generation.add_argument('--models', type=Path, default=ROOT / 'configs/models.yaml')
    generation.add_argument('--model', default='qwen35')
    generation.add_argument('--per-family', type=int, help='Explicitly labelled pilot, not the full 200-task grid')
    generation.add_argument('--reps', type=int, default=3)
    generation.add_argument('--systems', nargs='+', choices=('S0', 'S1'), default=['S0', 'S1'])
    generation.add_argument('--cache', type=Path, required=True)
    generation.add_argument('--out-dir', type=Path, required=True)
    generation.add_argument('--allow-live', action='store_true')
    generation.add_argument('--replay-source', type=Path)
    scoring = sub.add_parser('score')
    scoring.add_argument('--upstream', type=Path, required=True)
    scoring.add_argument('--data', type=Path, default=ROOT / 'typedflow-baseline/data/worfbench')
    scoring.add_argument('--runs-dir', type=Path, required=True)
    scoring.add_argument('--out-dir', type=Path, required=True)
    scoring.add_argument('--python', default=sys.executable)
    scoring.add_argument('--matching-model', required=True, help='Pinned local all-mpnet-base-v2 snapshot on D:')
    args = parser.parse_args(argv)
    if args.command == 'run':
        result = run(selected_tasks(args.data, args.per_family), load_profile(args.models, args.model),
                     args.upstream, args.cache, args.out_dir, reps=args.reps, systems=args.systems,
                     offline=not args.allow_live, replay_source=args.replay_source)
        print(json.dumps(result))
        return 0 if result['status'] == 'complete' else 2
    os.environ['CUDA_VISIBLE_DEVICES'] = ''  # scorer must not compete with Ollama
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    for directory in export(args.data, args.runs_dir, args.out_dir):
        wb.score_official(args.upstream, directory, model=args.matching_model, python=args.python)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
