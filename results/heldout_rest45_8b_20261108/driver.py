"""Held-out test tasks NOT in the predeclared 15-task subset (the other 45 executable test tasks), repetition 0.

Unchanged v1-freeze code, prompts, validators, budgets, fault schedule. Qwen3.5 4B uses the canonical profile; Qwen3 8B the
separate 8192-context trial profile. Fresh directory and cache per model. Approval: operator 'fix all these' (2026-11-08):
extend held-out coverage to the remaining test tasks. No tuning, no changes to anything after seeing results.
"""
import argparse, datetime, hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
import run_reduced_heldout as rrh
from typedflow.experiments.conditions import fingerprint
from typedflow.llm.profiles import load_profile

a = argparse.ArgumentParser(); a.add_argument('--model', choices=['4b', '8b'], required=True)
a.add_argument('--stage', required=True); a.add_argument('--allow-live', action='store_true'); args = a.parse_args(); live = args.allow_live
name = 'qwen35' if args.model == '4b' else 'qwen3'
OUT = ROOT / f'results/heldout_rest45_{args.model}_20261108'
plan, tasks15, primary, provenance, _ = rrh.preflight(require_freeze=True)
from typedflow.tasks.build_tasks import build_domains
cand = {}
for s in plan['task_sources']:
    data = (ROOT / s['path']).read_bytes()
    assert hashlib.sha256(data).hexdigest() == s['sha256']
    for row in map(json.loads, data.decode().splitlines()):
        cand[row['task_id']] = row
done = {t['task_id'] for t in tasks15}
tasks = sorted((t for t in cand.values() if t['split'] == 'test' and t['task_id'] not in done), key=lambda t: t['task_id'])
built = {t['task_id']: t for v in build_domains(('crm', 'product', 'scheduling')).values() for t in v}
assert len(tasks) == 45 and all(t == built[t['task_id']] for t in tasks)
if args.model == '4b':
    profile = primary
else:
    profile = load_profile(ROOT / 'tmp/qwen3-8192-trial.json', 'qwen3')
    assert profile.model == 'qwen3:8b' and profile.num_ctx == 8192 and profile.seed_base == 4015
    assert load_profile(ROOT / 'configs/models.yaml', 'qwen3').num_ctx == 4096
OUT.mkdir(parents=True, exist_ok=True)
ident = {'provenance': provenance, 'profile': profile.model_dump(), 'task_ids': [t['task_id'] for t in tasks], 'repetitions': [0],
         'note': 'remaining 45 executable test tasks; 8B uses the separate 8192 trial profile, canonical 4096 unchanged'}
p = OUT / 'identity.json'
if p.exists():
    assert json.loads(p.read_text()) == ident, 'identity changed; refuse resume'
else:
    p.write_text(json.dumps(ident, indent=2), encoding='utf8')
    (OUT / 'approval.json').write_text(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'approval': "Operator 'fix all these' (2026-11-08): extend held-out coverage to the remaining 45 test tasks.",
        'scope': 'repetition 0 only; no prompt/model/oracle/fault/budget change; no tuning'}, indent=2), encoding='utf8')
    shutil.copy2(Path(__file__), OUT / 'driver.py')
    if args.model == '8b': shutil.copy2(ROOT / 'tmp/qwen3-8192-trial.json', OUT / 'qwen3-8192-trial.json')
from typedflow.llm.ollama import OllamaAdapter
if live:
    from gpu_guard import wait_cool, require_memory
    verify = OllamaAdapter._verify_identity; verify(OllamaAdapter(profile))
    def paced(self):
        wait_cool(70, 'before held-out rest45 fresh inference', poll_seconds=5); require_memory(2); return verify(self)
    OllamaAdapter._verify_identity = paced
if args.stage == 'base':
    from typedflow.eval.base_run import grid
    r = grid(tasks, profile, OUT / 'base', OUT / 'unused.sqlite', reps=1, rates=(0., .25), offline=True, systems=('M0', 'M1'))
    print(json.dumps({'stage': 'base', 'rows': r['rows']}), flush=True); sys.exit(0)
from typedflow.catalog import load_domains
from typedflow.eval.oracle import evaluate
from typedflow.eval.run import run_grid, select_conditions
from typedflow.eval.tables import build_tables
from typedflow.experiments.moiz import MoizSystems
from typedflow.experiments.pilot import open_cache
cache = open_cache(OUT / 'tf.sqlite', {'evidence_kind': 'local_model_run', 'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
adapter = MoizSystems(OllamaAdapter(profile, cache=cache, offline=not live), profile.model_dump(), name,
    load_domains(('common', 'crm', 'product', 'scheduling')), evaluate, provenance, evidence_kind='local_model_run')
conds = select_conditions(args.stage, name, rates=(0., .25))
result = run_grid(adapter, tasks, conds, OUT / args.stage, [0], build_tables,
    {'frozen': True, 'scope': 'heldout_rest45', 'original_freeze': provenance['git_sha'], 'access_mode': 'live' if live else 'offline'})
assert result['runs'] == len(tasks) * len(conds), result['runs']
print(json.dumps({'stage': args.stage, 'rows': result['runs'], 'status': result['status']}), flush=True)
