"""X1 (exploratory, labelled): recovery policies on plans that already work.

Frozen v1-freeze code, prompts, validators, budgets and fault schedule. Base plans are the validated-DAG
(G1-B-dag) plans from the committed held-out runs whose fault-free oracle result was a pass, re-executed here
fault-free first (a plan that does not pass again is dropped and logged). Each kept plan is then run under the
same five recovery policies as g2/abl (E0, E1, E3, TF, TF-no-history) with identical budgets, at fault rates
0, .25 and .5 and fault repetitions 0-2. The fault schedule depends only on (task, rate, fault repetition), so
policies meet the same injected faults and can be compared pairwise. Nothing is tuned.
"""
import argparse, datetime, hashlib, json, shutil, sys
from copy import deepcopy
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
MAIN = Path(r'C:/Users/WinDows/OneDrive/Desktop/agentic project')
import run_reduced_heldout as rrh
from typedflow.experiments.conditions import fingerprint
from typedflow.llm.profiles import load_profile

ap = argparse.ArgumentParser()
ap.add_argument('--model', choices=['4b', '8b'], required=True)
ap.add_argument('--allow-live', action='store_true')
args = ap.parse_args(); live = args.allow_live
name = 'qwen35' if args.model == '4b' else 'qwen3'
OUT = ROOT / f'results/x1_exec_recovery_{args.model}_20261108'
SOURCES = {'4b': ['heldout420_20261107', 'heldout_rep1_20261108', 'heldout_rep2_20261108', 'heldout_rest45_4b_20261108'],
           '8b': ['heldout_8b_20261108', 'heldout_8b_rep1_20261108', 'heldout_8b_rep2_20261108', 'heldout_rest45_8b_20261108']}[args.model]
RATES = (0.0, 0.25, 0.5)
FAULT_REPS = (0, 1, 2)

plan, tasks15, primary, provenance, _ = rrh.preflight(require_freeze=True)
if args.model == '4b':
    profile = primary
else:
    profile = load_profile(ROOT / 'tmp/qwen3-8192-trial.json', 'qwen3')
    assert profile.model == 'qwen3:8b' and profile.num_ctx == 8192 and load_profile(ROOT / 'configs/models.yaml', 'qwen3').num_ctx == 4096
cand = {}
for s in plan['task_sources']:
    data = (ROOT / s['path']).read_bytes()
    assert hashlib.sha256(data).hexdigest() == s['sha256']
    for row in map(json.loads, data.decode().splitlines()):
        cand[row['task_id']] = row
tests = {k: v for k, v in cand.items() if v['split'] == 'test'}
assert len(tests) == 60

# Base plans: G1-B-dag rows that passed fault-free, deduplicated by (task, spec).
base_plans = {}
for folder in SOURCES:
    for path in sorted((MAIN / 'results' / folder).rglob('runs.jsonl')):
        if {'verified-replay', 'replay', 'rl-replay'} & set(path.parts) or path.parent.name != 'g1':
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            r = json.loads(line)
            if r['system'] != 'G1-B-dag' or not r['outcome']['oracle_pass'] or r['generation']['status'] != 'ok':
                continue
            spec = r['spec_versions'][-1]['spec']
            key = (r['task_id'], fingerprint(spec))
            base_plans.setdefault(key, {'task_id': r['task_id'], 'spec': spec, 'spec_sha256': key[1], 'source_folder': folder,
                                        'source_run_id': r['run_id'], 'source_rep': r['rep']})
plans = sorted(base_plans.values(), key=lambda p: (p['task_id'], p['spec_sha256']))

OUT.mkdir(parents=True, exist_ok=True)
ident = {'provenance': provenance, 'profile': profile.model_dump(), 'rates': list(RATES), 'fault_reps': list(FAULT_REPS),
         'policies': ['E0', 'E1', 'E3', 'TF', 'TF-no-history'],
         'plans': [{k: p[k] for k in ('task_id', 'spec_sha256', 'source_folder', 'source_run_id', 'source_rep')} for p in plans]}
p = OUT / 'identity.json'
if p.exists():
    assert json.loads(p.read_text()) == ident, 'identity changed; refuse resume'
else:
    p.write_text(json.dumps(ident, indent=2), encoding='utf8')
    (OUT / 'approval.json').write_text(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'approval': "Operator 2026-11-08: 'yes run it we need good data' (recovery on executable plans, exploratory).",
        'scope': 'exploratory; frozen sources; no tuning; separate from the pre-registered held-out grids'}, indent=2), encoding='utf8')
    shutil.copy2(Path(__file__), OUT / 'driver.py')
    if args.model == '8b': shutil.copy2(ROOT / 'tmp/qwen3-8192-trial.json', OUT / 'qwen3-8192-trial.json')

from typedflow.llm.ollama import OllamaAdapter
if live:
    from gpu_guard import wait_cool, require_memory
    verify = OllamaAdapter._verify_identity; verify(OllamaAdapter(profile))
    def paced(self):
        wait_cool(70, 'before X1 fresh inference', poll_seconds=5); require_memory(2); return verify(self)
    OllamaAdapter._verify_identity = paced
from typedflow.catalog import load_domains
from typedflow.eval.oracle import evaluate
from typedflow.experiments.model_io import CapturedLLM, logical_totals
from typedflow.experiments.moiz import safe_task
from typedflow.experiments.pilot import open_cache
from typedflow.repair.budget import BudgetLimits
from typedflow.repair.controller import RepairController
from typedflow.runtime.agent import run_workflow
from typedflow.runtime.faults import FaultConfig

catalog = load_domains(('common', 'crm', 'product', 'scheduling'))
cache = open_cache(OUT / 'tf.sqlite', {'evidence_kind': 'local_model_run', 'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
llm = OllamaAdapter(profile, cache=cache, offline=not live)
pdict = profile.model_dump()
POLICIES = {'E0': ('none', True, BudgetLimits(0, 20, 4000)), 'E1': ('fixed', True, BudgetLimits(2, 20, 4000)),
            'E3': ('model', True, BudgetLimits(10, 60, 40000)), 'TF': ('model', True, BudgetLimits(2, 20, 4000)),
            'TF-no-history': ('model', False, BudgetLimits(2, 20, 4000))}

path = OUT / 'runs.jsonl'
done = set()
if path.exists():
    for line in path.read_text(encoding='utf-8').splitlines():
        r = json.loads(line); done.add((r['task_id'], r['spec_sha256'], r['policy'], r['fault_rate'], r['fault_rep']))
dropped = OUT / 'dropped_plans.jsonl'


def execute(pl, policy, rate, frep):
    mode, hist, budgets = POLICIES[policy]
    task = tests[pl['task_id']]
    io = CapturedLLM(llm, pdict)
    ctrl = RepairController(io, mode=mode, include_history=hist)
    trace = []
    res = run_workflow(deepcopy(pl['spec']), task['inputs'], task=safe_task(task), catalog=catalog,
                       fault_config=FaultConfig(task_id=task['task_id'], rate=rate, rep=frep),
                       recovery_controller=ctrl, budget_limits=budgets, trace_callback=trace.append)
    verdict = evaluate(task, res.terminal, res.final_output, res.final_store)
    totals = logical_totals(io.records)
    return {'task_id': task['task_id'], 'domain': task['domain'], 'model': profile.model, 'spec_sha256': pl['spec_sha256'],
            'source_folder': pl['source_folder'], 'source_run_id': pl['source_run_id'], 'policy': policy, 'fault_rate': rate,
            'fault_rep': frep, 'terminal': res.terminal, 'oracle_pass': verdict.passed, 'oracle_errors': list(verdict.errors),
            'end_reason': res.end_reason, 'runtime_failure': res.runtime_failure, 'abstained': res.terminal == 'abstained',
            'faults_realised': res.faults_realised, 'faults_rejected': res.faults_rejected, 'recoverable': res.recoverable,
            'failures': [f.to_dict() for f in res.failures], 'recovery_decisions': res.recovery_decisions,
            'cost': {**res.cost, **totals, 'llm_calls': len(io.records)}, 'llm_calls': io.records, 'trace_events': len(trace),
            'experiment_valid': bool(res.experiment_valid and totals['usage_complete']), 'budgets': __import__('dataclasses').asdict(budgets)}


n_new = 0
with path.open('a', encoding='utf-8') as out:
    # 1. fault-free re-check of each base plan; drop anything that no longer passes
    keep = []
    for pl in plans:
        r = execute(pl, 'E0', 0.0, 0)
        if r['oracle_pass'] and r['experiment_valid']:
            keep.append(pl)
            if (pl['task_id'], pl['spec_sha256'], 'E0', 0.0, 0) not in done:
                out.write(json.dumps(r) + '\n'); out.flush(); done.add((pl['task_id'], pl['spec_sha256'], 'E0', 0.0, 0)); n_new += 1
        else:
            with dropped.open('a', encoding='utf-8') as d:
                d.write(json.dumps({k: r[k] for k in ('task_id', 'spec_sha256', 'oracle_pass', 'oracle_errors', 'experiment_valid')}) + '\n')
    for pl in keep:
        for rate in RATES:
            for frep in (FAULT_REPS if rate else (0,)):
                for policy in POLICIES:
                    key = (pl['task_id'], pl['spec_sha256'], policy, rate, frep)
                    if key in done:
                        continue
                    r = execute(pl, policy, rate, frep)
                    out.write(json.dumps(r) + '\n'); out.flush(); done.add(key); n_new += 1
print(json.dumps({'model': args.model, 'plans': len(plans), 'kept': len(keep), 'rows_written_now': n_new, 'rows_total': len(done)}), flush=True)
