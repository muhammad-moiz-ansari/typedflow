"""Held-out secondary-model (Qwen3 8B) runs on the 15 predeclared test tasks, repetition REP (seed 4015+REP).

Unchanged v1-freeze code/prompts/validators/budgets. The 8B model uses the separately labelled
8,192-context trial profile that the dev comparison used (the canonical 4,096 profile stays in
configs/models.yaml, unchanged). Fresh evidence directory and cache. Approval: the operator's
instruction on 2026-11-08 to run the 8B model on the held-out tasks.
"""
import argparse, datetime, hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
from run_reduced_heldout import preflight
from typedflow.experiments.conditions import fingerprint
from typedflow.llm.profiles import load_profile
OLD = ROOT / 'results/heldout_reduced_20261107'
REP = int(sys.argv[sys.argv.index('--rep') + 1])
assert REP in (1, 2)
OUT = ROOT / f'results/heldout_8b_rep{REP}_20261108'
TRIAL = ROOT / 'tmp/qwen3-8192-trial.json'
COUNTS = {'g1': 105, 'g2x': 150}

plan, tasks, primary, provenance, _ = preflight(require_freeze=True)
original = json.loads((OLD / 'frozen-identity.json').read_text())
assert provenance['git_sha'] == original['provenance']['git_sha'] and [t['task_id'] for t in tasks] == original['task_ids']
profile = load_profile(TRIAL, 'qwen3')
assert profile.model == 'qwen3:8b' and profile.num_ctx == 8192 and profile.max_output_tokens == 1500 and profile.seed_base == 4015
canon = load_profile(ROOT / 'configs/models.yaml', 'qwen3')
assert canon.digest == profile.digest and canon.num_ctx == 4096
OUT.mkdir(parents=True, exist_ok=True)
ident = {'provenance': provenance, 'profile': profile.model_dump(), 'canonical_profile_num_ctx': canon.num_ctx,
         'profile_note': 'explicitly separate 8192-context trial profile, same as the dev 8B comparison; canonical 4096 unchanged',
         'task_ids': original['task_ids'], 'repetitions': [REP], 'counts': COUNTS, 'plan_sha256': original['plan_sha256'],
         'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
p = OUT / 'identity.json'
if p.exists():
    assert json.loads(p.read_text()) == ident, 'identity changed; refuse resume'
else:
    p.write_text(json.dumps(ident, indent=2), encoding='utf8')
    (OUT / 'approval.json').write_text(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'approval': 'Operator instruction 2026-11-08: run 8B reps 1 and 2 on the held-out tasks.',
        'scope': 'g1 (105) and g2x (150) at repetition %d on' % REP + ' the 15 predeclared tasks; no prompt/validator/oracle/budget change; no tuning'}, indent=2), encoding='utf8')
    shutil.copy2(Path(__file__), OUT / 'driver.py'); shutil.copy2(TRIAL, OUT / 'qwen3-8192-trial.json')

a = argparse.ArgumentParser(); a.add_argument('--stage', choices=list(COUNTS), required=True); a.add_argument('--allow-live', action='store_true'); a.add_argument('--rep', type=int, required=True)
args = a.parse_args(); live = args.allow_live
from typedflow.llm.ollama import OllamaAdapter
if live:
    from gpu_guard import wait_cool, require_memory
    verify = OllamaAdapter._verify_identity; verify(OllamaAdapter(profile))
    def paced(self):
        wait_cool(70, 'before held-out 8B fresh inference', poll_seconds=5); require_memory(2); return verify(self)
    OllamaAdapter._verify_identity = paced
from typedflow.catalog import load_domains
from typedflow.eval.oracle import evaluate
from typedflow.eval.run import run_grid, select_conditions
from typedflow.eval.tables import build_tables
from typedflow.experiments.moiz import MoizSystems
from typedflow.experiments.pilot import open_cache
cache = open_cache(OUT / 'tf.sqlite', {'evidence_kind': 'local_model_run', 'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
adapter = MoizSystems(OllamaAdapter(profile, cache=cache, offline=not live), profile.model_dump(), 'qwen3',
    load_domains(('common', 'crm', 'product', 'scheduling')), evaluate, provenance, evidence_kind='local_model_run')
result = run_grid(adapter, tasks, select_conditions(args.stage, 'qwen3', rates=(0., .25)), OUT / args.stage, [REP], build_tables,
    {'frozen': True, 'scope': 'heldout_secondary_8b', 'original_freeze': provenance['git_sha'], 'access_mode': 'live' if live else 'offline'})
assert result['runs'] == COUNTS[args.stage], result['runs']
print(json.dumps({'stage': args.stage, 'rows': result['runs'], 'status': result['status']}), flush=True)
