"""Approved fixed held-out subset; delegates to unchanged experiment runners."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
PLAN = ROOT / 'submission/heldout_reduction_proposal.json'
STAGES = ('g1', 'g2', 'abl', 'g3', 'base')


def selected_tasks(plan, root=ROOT):
    """Select only predeclared IDs; verify source bytes and template coverage."""
    candidates = {}
    for source in plan['task_sources']:
        data = (root / source['path']).read_bytes()
        if hashlib.sha256(data).hexdigest() != source['sha256']:
            raise ValueError('Frozen task source changed')
        for row in map(json.loads, data.decode('utf-8').splitlines()):
            if row['task_id'] in candidates:
                raise ValueError('Duplicate task ID')
            candidates[row['task_id']] = row
    chosen, pairs = [], set()
    for item in plan['tasks']:
        task = candidates[item['task_id']]
        pair = task['domain'], task['template']
        if task['split'] != 'test' or pair != (item['domain'], item['template']) or pair in pairs:
            raise ValueError('Invalid fixed task selection')
        first = min(t['task_id'] for t in candidates.values()
                    if (t['domain'], t['template']) == pair)
        if first != task['task_id']:
            raise ValueError('Selection differs from predeclared first-ID rule')
        pairs.add(pair)
        chosen.append(task)
    if len(chosen) != 15 or len(pairs) != 15 or plan['repetitions'] != [0, 1, 2]:
        raise ValueError('Approved task/repetition scope changed')
    if pairs != {(t['domain'], t['template']) for t in candidates.values()}:
        raise ValueError('Missing held-out template')
    return chosen


def preflight(require_freeze=True):
    from typedflow.eval.run import collect_provenance, frozen
    from typedflow.experiments.conditions import conditions
    from typedflow.llm.profiles import load_profile
    from typedflow.tasks.build_tasks import build_domains
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    if plan['status'] != 'approved_not_yet_complete':
        raise ValueError('Scope has not been approved')
    tasks = selected_tasks(plan)
    built = {t['task_id']: t for values in build_domains(('crm', 'product', 'scheduling')).values() for t in values}
    if any(t != built[t['task_id']] for t in tasks):
        raise ValueError('Committed task bytes and current builder disagree')
    counts = {s: len(tasks) * 3 * len(conditions(s, 'qwen35', rates=(0., .25))) for s in STAGES if s != 'base'}
    counts['base'] = len(tasks) * 3 * 2 * 3
    if counts != {s: plan['grids'][s]['rows'] for s in STAGES} or sum(counts.values()) != 1350:
        raise ValueError('Current runner does not implement approved grid')
    provenance = collect_provenance()
    if provenance['git_dirty'] or (require_freeze and not frozen()):
        raise ValueError('Run requires clean experiment sources and v1-freeze at HEAD')
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    if profile.num_ctx != 8192 or profile.max_output_tokens != 1500 or profile.seed_base != 4015:
        raise ValueError('Canonical approved profile changed')
    return plan, tasks, profile, provenance, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--stage', choices=STAGES)
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'results/heldout_reduced_20261107')
    parser.add_argument('--allow-live', action='store_true')
    args = parser.parse_args()
    plan, tasks, profile, provenance, counts = preflight(require_freeze=not args.preflight)
    if args.preflight:
        print(json.dumps({'tasks': len(tasks), 'rows': counts, 'total': sum(counts.values()), 'provenance': provenance}))
        return
    if args.stage is None:
        parser.error('--stage is required')
    identity = {'plan_sha256': hashlib.sha256(PLAN.read_bytes()).hexdigest(), 'provenance': provenance,
                'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                'profile': profile.model_dump(), 'task_ids': [t['task_id'] for t in tasks], 'rows': counts}
    args.out_dir.mkdir(parents=True, exist_ok=True)
    path = args.out_dir / 'frozen-identity.json'
    if path.exists() and json.loads(path.read_text()) != identity:
        raise ValueError('Frozen run identity changed; resume refused')
    if not path.exists():
        path.write_text(json.dumps(identity, indent=2), encoding='utf-8')
        (args.out_dir / 'approved-plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    from gpu_guard import wait_cool, require_memory
    from typedflow.llm.ollama import OllamaAdapter
    verify = OllamaAdapter._verify_identity
    if args.allow_live:
        verify(OllamaAdapter(profile))
        def paced(self):
            wait_cool(70, 'before held-out fresh inference', poll_seconds=5)
            require_memory(2)
            return verify(self)
        OllamaAdapter._verify_identity = paced
    if args.stage == 'base':
        from typedflow.eval.base_run import grid
        result = grid(tasks, profile, args.out_dir / 'base', args.out_dir / 'rl.sqlite',
                      reps=3, rates=(0., .25), offline=not args.allow_live)
        observed = result['rows']
    else:
        from typedflow.catalog import load_domains
        from typedflow.eval.oracle import evaluate
        from typedflow.eval.run import run_grid, select_conditions
        from typedflow.eval.tables import build_tables
        from typedflow.experiments.moiz import MoizSystems
        from typedflow.experiments.pilot import open_cache
        from typedflow.experiments.conditions import fingerprint
        cache = open_cache(args.out_dir / 'tf.sqlite', {'evidence_kind': 'local_model_run',
                           'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
        llm = OllamaAdapter(profile, cache=cache, offline=not args.allow_live)
        adapter = MoizSystems(llm, profile.model_dump(), 'qwen35',
                             load_domains(('common', 'crm', 'product', 'scheduling')), evaluate,
                             provenance, evidence_kind='local_model_run')
        result = run_grid(adapter, tasks, select_conditions(args.stage, 'qwen35', rates=(0., .25)),
                          args.out_dir / args.stage, range(3), build_tables,
                          {'frozen': True, 'scope': 'approved_reduced_heldout', 'plan_sha256': identity['plan_sha256'],
                           'access_mode': 'live' if args.allow_live else 'offline'})
        observed = result['runs']
    if observed != counts[args.stage]:
        raise ValueError('Stage did not finish its full approved row count')
    print(json.dumps({'stage': args.stage, 'rows': observed, 'status': result['status']}), flush=True)


if __name__ == '__main__':
    main()
