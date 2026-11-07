"""Held-out R-L (LangGraph) baseline on the 15 predeclared tasks, rep 0, rates 0/.25.

Runs on the unchanged v1-freeze sources. Fresh evidence directory; nothing from the 420-row
evaluation is modified. Approval: group head, 'okay lets do 450 first then if i get time we can
do that' (R-L was part of the approved 1,350 plan), and the operator's 'A then B' on 2026-11-08.
"""
import argparse, datetime, hashlib, json, sys
from pathlib import Path
ROOT = Path.cwd()
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tools'))
from run_reduced_heldout import preflight
OLD = ROOT / 'results/heldout_reduced_20261107'
OUT = ROOT / 'results/heldout_rl_reps_20261108'

plan, tasks, profile, provenance, _ = preflight(require_freeze=True)
original = json.loads((OLD / 'frozen-identity.json').read_text())
assert provenance['git_sha'] == original['provenance']['git_sha'] == '839b8ca63f923dd32dfbfcc285540b709e4a85a2'
assert profile.model_dump() == original['profile'] and [t['task_id'] for t in tasks] == original['task_ids']
OUT.mkdir(parents=True, exist_ok=True)
ident = {'provenance': provenance, 'original_provenance_hashes': {k: original['provenance'][k] for k in ('source_sha256', 'sherpa_source_sha256')},
         'hash_difference_note': 'Same commit and pinned Sherpa; source hashes differ because this checkout was made on another machine (line endings/install path).',
         'profile': profile.model_dump(), 'task_ids': original['task_ids'], 'repetitions': [0, 1, 2], 'rates': [0.0, 0.25],
         'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'plan_sha256': original['plan_sha256']}
p = OUT / 'frozen-identity.json'
if p.exists():
    assert json.loads(p.read_text()) == ident, 'identity changed; refuse resume'
else:
    p.write_text(json.dumps(ident, indent=2), encoding='utf8')
    (OUT / 'approval.json').write_text(json.dumps({'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'approval': 'Operator instruction "A then B" (2026-11-08) following the group head 450-first amendment; R-L was in the approved plan.',
        'scope': 'R-L only, 15 tasks x rates 0/.25 x reps 0-2 = 90 rows (rep 0 is a fresh-cache re-run; the original rep-0 evidence is results/heldout_rl_20261108); no prompt/model/oracle/budget changes; no test-based tuning'}, indent=2), encoding='utf8')
    import shutil; shutil.copy2(Path(__file__), OUT / 'driver.py')

from gpu_guard import wait_cool, require_memory
from typedflow.llm.ollama import OllamaAdapter
from typedflow.eval import rl_run
a = argparse.ArgumentParser(); a.add_argument('--allow-live', action='store_true'); live = a.parse_args().allow_live
if live:
    verify = OllamaAdapter._verify_identity; verify(OllamaAdapter(profile))
    def paced(self):
        wait_cool(70, 'before held-out R-L fresh inference', poll_seconds=5); require_memory(2); return verify(self)
    OllamaAdapter._verify_identity = paced
result = rl_run.grid(tasks, profile, OUT / 'rl', OUT / 'rl.sqlite', reps=3, rates=(0., .25), offline=not live)
print(json.dumps({k: result[k] for k in result if k in ('rows', 'runs', 'invalid', 'status')}), flush=True)
