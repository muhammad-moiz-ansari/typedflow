import json,sys
from pathlib import Path
ROOT=Path.cwd(); sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'tools'))
from run_reduced_heldout import preflight
from typedflow.eval import rl_run
from typedflow.llm.cache import canonical_key
plan,tasks,profile,prov,_=preflight(require_freeze=True)
OUT=ROOT/'results/heldout_rl_reps_20261108'
dest=ROOT/'tmp/rl-reps-replay'
import shutil; shutil.rmtree(dest,ignore_errors=True)
rl_run.grid(tasks,profile,dest,OUT/'rl.sqlite',reps=3,rates=(0.,.25),offline=True,replay_source=OUT/'rl')
rd=lambda p:{r['run_id']:r for r in map(json.loads,(p/'runs.jsonl').read_text(encoding='utf8').splitlines())}
a,b=rd(OUT/'rl'),rd(dest)
assert a.keys()==b.keys(),'run ids differ'
for k,r in a.items():
    o=b[k]
    for f in ('terminal','final_output','final_store','oracle','experiment_valid','faults_realised','faults_rejected','tool_calls'):
        assert canonical_key(r[f])==canonical_key(o[f]),(k,f)
    assert not any((not c['cache_hit']) and not c.get('error') for c in o['llm_calls']),'fresh call during replay'
print(json.dumps({'identical_observations':len(a),'fresh_inference_calls':0}))
