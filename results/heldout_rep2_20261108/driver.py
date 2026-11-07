"""Held-out repetition 1 (decoding seed 4016) on the unchanged v1-freeze sources.

Same 15 tasks, conditions, rates, prompts, models and budgets as the 420-row repetition 0.
Fresh evidence directory; the existing cache is copied (backup API) so identical prompts reuse
recorded responses and everything else is fresh inference. Approval: group head 450-first
amendment ('if i get time we can do that') and the operator's 'A then B' on 2026-11-08.
"""
import argparse, datetime, hashlib, json, shutil, sqlite3, sys
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
from run_reduced_heldout import preflight
from typedflow.experiments.conditions import fingerprint
MAIN = Path(r'C:/Users/WinDows/OneDrive/Desktop/agentic project')
OLD = ROOT / 'results/heldout_reduced_20261107'
OUT = ROOT / 'results/heldout_rep2_20261108'
COUNTS = {'g1': 105, 'g2': 150, 'abl': 30, 'g3': 75}
REP = 2

plan, tasks, profile, provenance, _ = preflight(require_freeze=True)
original = json.loads((OLD / 'frozen-identity.json').read_text())
assert provenance['git_sha'] == original['provenance']['git_sha'] and profile.model_dump() == original['profile']
assert [t['task_id'] for t in tasks] == original['task_ids']
OUT.mkdir(parents=True, exist_ok=True)
ident = {'provenance': provenance, 'profile': profile.model_dump(), 'task_ids': original['task_ids'], 'repetitions': [REP],
         'decoding_seed': profile.seed_base + REP, 'counts': COUNTS, 'plan_sha256': original['plan_sha256'],
         'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
p = OUT / 'identity.json'
if p.exists():
    assert json.loads(p.read_text()) == ident, 'identity changed; refuse resume'
else:
    p.write_text(json.dumps(ident, indent=2), encoding='utf8')
    (OUT / 'approval.json').write_text(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'approval': 'Operator "A then B" (2026-11-08); group head: 450 first, then the rest if time allows.',
        'scope': 'repetition 2 only; no task/prompt/model/oracle/fault/budget changes; no test-based tuning',
        'note': 'Rep 0 rows are never pooled into this directory.'}, indent=2), encoding='utf8')
    shutil.copy2(Path(__file__), OUT / 'driver.py')
    with sqlite3.connect(ROOT / 'results/heldout_rep1_20261108/tf.sqlite') as src, sqlite3.connect(OUT / 'tf.sqlite') as dst:
        src.backup(dst)

a = argparse.ArgumentParser(); a.add_argument('--stage', choices=list(COUNTS) + ['base'], required=True)
a.add_argument('--allow-live', action='store_true'); args = a.parse_args(); live = args.allow_live
from typedflow.llm.ollama import OllamaAdapter
if live:
    from gpu_guard import wait_cool, require_memory
    verify = OllamaAdapter._verify_identity; verify(OllamaAdapter(profile))
    def paced(self):
        wait_cool(70, 'before held-out rep2 fresh inference', poll_seconds=5); require_memory(2); return verify(self)
    OllamaAdapter._verify_identity = paced
if args.stage == 'base':   # manual controls only, deterministic CPU; rep 0 is regenerated and ignored
    from typedflow.eval.base_run import grid
    r = grid(tasks, profile, OUT / 'base', OUT / 'rl-unused.sqlite', reps=3, rates=(0., .25), offline=True, systems=('M0', 'M1'))
    print(json.dumps({'stage': 'base', 'rows': r['rows']}), flush=True); sys.exit(0)
from typedflow.catalog import load_domains
from typedflow.eval.oracle import evaluate
from typedflow.eval.run import run_grid, select_conditions
from typedflow.eval.tables import build_tables
from typedflow.experiments.moiz import MoizSystems
from typedflow.experiments.pilot import open_cache
cache = open_cache(OUT / 'tf.sqlite', {'evidence_kind': 'local_model_run', 'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
adapter = MoizSystems(OllamaAdapter(profile, cache=cache, offline=not live), profile.model_dump(), 'qwen35',
    load_domains(('common', 'crm', 'product', 'scheduling')), evaluate, provenance, evidence_kind='local_model_run')
result = run_grid(adapter, tasks, select_conditions(args.stage, 'qwen35', rates=(0., .25)), OUT / args.stage, [REP], build_tables,
    {'frozen': True, 'scope': 'heldout_repetition_1', 'original_freeze': provenance['git_sha'], 'access_mode': 'live' if live else 'offline'})
assert result['runs'] == COUNTS[args.stage], result['runs']
print(json.dumps({'stage': args.stage, 'rows': result['runs'], 'status': result['status']}), flush=True)
