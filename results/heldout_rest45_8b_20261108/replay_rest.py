"""Replay dev observations offline, including recorded provider failures.

Successful text comes only from the live SQLite cache. Failed calls are raised
from the source call ledger with their original known/unknown usage, never
stored as successful completions. The repaired DAG control uses the observed
first TypedFlow DAG request from its paired validated arm, not its regeneration.
"""
from collections import defaultdict, deque
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from typedflow.experiments.conditions import Condition, fingerprint
from typedflow.llm.ollama import CallUsage, OllamaAdapter, OllamaError
from typedflow.llm.cache import OfflineCacheMiss


class RecordedLLM:
    def __init__(self, base):
        if not base.offline:
            raise ValueError('Recorded replay requires an offline adapter')
        self.base, self.profile = base, base.profile
        self.calls, self.unmatched = [], []
        self.frames = {}

    def bind(self, frames, fallback=()):
        self.unmatched = []
        grouped = defaultdict(deque)
        for call in frames:
            if fingerprint(call['messages']) != call['messages_sha256']:
                raise ValueError('Source request hash differs')
            grouped[(call['purpose'], call['rep'], call['messages_sha256'])].append(call)
        extra = defaultdict(deque)
        for call in fallback:
            if fingerprint(call['messages']) != call['messages_sha256']:
                raise ValueError('Paired request hash differs')
            extra[(call['purpose'], call['rep'], call['messages_sha256'])].append(call)
        for key, values in extra.items():
            if key not in grouped:
                grouped[key] = values
        self.frames = grouped

    def complete(self, messages, purpose, rep=0):
        key = (purpose, rep, fingerprint(messages))
        queue = self.frames.get(key)
        frame = queue.popleft() if queue else None
        if frame is None: json.dump(messages, open('tmp/dbg_req.json','w'))
        usage = None
        if frame is not None:
            p = self.profile
            usage = CallUsage(purpose, rep, 'json', p.model, p.digest, p.quantization,
                              p.ollama_version, frame['in_tokens'], frame['out_tokens'],
                              frame['latency_ms'], cache_hit=True, error=frame['error'])
        if frame is not None and frame['error']:
            self.calls.append(usage)
            raise OllamaError(frame['error'])
        try:
            result = self.base.complete(messages, purpose, rep)
        except OfflineCacheMiss:
            self.unmatched.append(key)
            raise
        if usage is not None:
            result.usage = usage
        self.calls.append(result.usage)
        return result


def condition(row):
    from typedflow.repair.budget import BudgetLimits
    c = row['condition']
    return Condition(row['exp_id'], row['system'], row['model'], row['fault_rate'],
                     BudgetLimits(**c['budgets']), row['representation'], c['static_validation'], c['include_history'])


def signature(c):
    return (c.system, c.model, c.fault_rate, tuple(asdict(c.budgets).values()),
            c.representation, c.static_validation, c.include_history)


def main():
    import argparse
    from typedflow.catalog import load_domains
    from typedflow.eval.oracle import evaluate
    from typedflow.eval.run import collect_provenance, run_grid
    from typedflow.eval.tables import build_tables
    from typedflow.experiments.moiz import MoizSystems
    from typedflow.experiments.pilot import open_cache
    from typedflow.llm.profiles import OllamaProfile
    from typedflow.tasks.build_tasks import build_domains
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.out_dir.exists() or not args.cache.is_file():
        parser.error('Use a fresh output directory and an existing live cache')
    content = (args.source / 'runs.jsonl').read_bytes()
    source = [json.loads(line) for line in content.decode().splitlines()]
    if not source or any(r['split'] != 'test' or r['evidence_kind'] != 'local_model_run' for r in source):
        parser.error('Expected recorded live held-out evidence')
    if any(r['model_profile'] != source[0]['model_profile'] or r['exp_id'] != source[0]['exp_id'] for r in source):
        parser.error('Replay one model profile and experiment at a time')
    profile = OllamaProfile.model_validate(source[0]['model_profile'])
    cache = open_cache(args.cache, {'evidence_kind': 'local_model_run',
                                   'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
    llm = RecordedLLM(OllamaAdapter(profile, cache=cache, offline=True))
    lookup = {(signature(condition(r)), r['task_id'], r['rep']): r for r in source}
    if len(lookup) != len(source):
        parser.error('Duplicate source condition/task/repetition')
    provenance = {**collect_provenance(), 'recorded_source_sha256': hashlib.sha256(content).hexdigest(),
                  'replay_method': 'request_keyed_cache_and_recorded_errors',
                  'replay_driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    links, comparisons = {}, []
    class ReplaySystems(MoizSystems):
        def run_condition(self, task, c, rep=0):
            original = lookup[(signature(c), task['task_id'], rep)]
            if fingerprint(task) != original['task_sha256']:
                raise ValueError('Task changed since original observation')
            peer = next((r for r in source if c.system == 'G1-A-dag' and r['system'] == 'G1-B-dag'
                         and r['task_id'] == task['task_id'] and r['rep'] == rep), None)
            corrected = bool(peer and original['first_attempt_id'] != peer['first_attempt_id'])
            llm.bind(original['llm_calls'], peer['llm_calls'] if peer else [])
            result = super().run_condition(task, c, rep)
            if llm.unmatched:
                raise ValueError(f'Unrecorded offline request: {llm.unmatched} {c.system} {task["task_id"]} {[x["messages_sha256"][:8] for x in original["llm_calls"]]}')
            links[result['run_id']] = original['run_id']
            same = result['outcome'] == original['outcome'] and result['spec_versions'] == original['spec_versions']
            if not corrected and not same:
                raise ValueError(f'Unexpected replay outcome/version difference: {c.system} {task["task_id"]}')
            if not corrected:
                for key in ('in_tokens', 'out_tokens', 'usage_complete'):
                    if result['cost'][key] != original['cost'][key]:
                        raise ValueError(f'Logical usage differs: {key}')
            if peer:
                candidate = result['spec_versions'][0]['spec'] if result['spec_versions'] else None
                paired = peer['spec_versions'][0]['spec'] if peer['spec_versions'] else None
                if candidate != paired:
                    raise ValueError('DAG control did not use the paired first candidate')
            if result['cost']['inference_in_tokens'] or result['cost']['inference_out_tokens']:
                raise ValueError('Replay reports fresh inference')
            comparisons.append({'run_id': result['run_id'], 'source_run_id': original['run_id'],
                                'same_outcome_versions': same, 'corrected_dag_control': corrected})
            return result
    adapter = ReplaySystems(llm, profile.model_dump(), source[0]['model'],
                            load_domains(('common', 'crm', 'product', 'scheduling')), evaluate,
                            provenance, evidence_kind='recorded_heldout_replay')
    import hashlib as _h
    from tools import run_reduced_heldout as rrh
    _plan = json.loads(rrh.PLAN.read_text(encoding='utf-8'))
    built = {}
    for _s in _plan['task_sources']:
        _d = (ROOT / _s['path']).read_bytes()
        assert _h.sha256(_d).hexdigest() == _s['sha256']
        for _row in map(json.loads, _d.decode().splitlines()):
            built[_row['task_id']] = _row
    tasks = [built[key] for key in dict.fromkeys(r['task_id'] for r in source)]
    selected = list({signature(condition(r)): condition(r) for r in source}.values())
    summary = run_grid(adapter, tasks, selected, args.out_dir, sorted({r['rep'] for r in source}), build_tables,
                       {'access_mode': 'recorded_offline_replay', 'source': str(args.source),
                        'source_sha256': hashlib.sha256(content).hexdigest(), 'not_independent_samples': True})
    (args.out_dir / 'replay-comparison.json').write_text(json.dumps(comparisons, indent=2), encoding='utf-8')
    print(json.dumps({'rows': summary['runs'], 'status': summary['status'],
                      'unchanged_unmodified_controls': sum(c['same_outcome_versions'] for c in comparisons if not c['corrected_dag_control']),
                      'corrected_dag_control_rows': sum(c['corrected_dag_control'] for c in comparisons), 'new_inference_tokens': 0}))


if __name__ == '__main__':
    main()
