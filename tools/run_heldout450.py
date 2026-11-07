"""Approved one-repetition continuation on unchanged v1-freeze sources."""
import argparse,datetime,hashlib,json,shutil,sqlite3,sys
from pathlib import Path
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tools'))
from run_reduced_heldout import preflight
from typedflow.experiments.conditions import fingerprint
OLD=ROOT/'results/heldout_reduced_20261107'
OUT=ROOT/'results/heldout450_20261107'
COUNTS={'g1':105,'g2':150,'abl':30,'g3':75,'base':90}

def setup(prepare=False):
 plan,tasks,profile,provenance,_=preflight(require_freeze=True)
 original=json.loads((OLD/'frozen-identity.json').read_text())
 assert provenance==original['provenance'] and profile.model_dump()==original['profile']
 assert [t['task_id'] for t in tasks]==original['task_ids']
 identity={'provenance':provenance,'profile':profile.model_dump(),'task_ids':original['task_ids'],
  'original_plan_sha256':original['plan_sha256'],'repetitions':[0],'seed':4015,'counts':COUNTS,
  'driver_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
  'approval':'Group head: okay lets do 450 first then if i get time we can do that',
  'scope':'Only repetition count reduced; no task/prompt/model/oracle/fault/budget changes'}
 OUT.mkdir(parents=True,exist_ok=True);p=OUT/'identity.json'
 if p.exists():
  if json.loads(p.read_text())!=identity:raise ValueError('450-row identity changed; refuse resume')
 elif not prepare:raise ValueError('Prepare fixed evidence directory first')
 else:
  p.write_text(json.dumps(identity,indent=2),encoding='utf8')
  (OUT/'approval.json').write_text(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
   'approval':identity['approval'],'retained_extra_rows':'Original repetition-1 rows remain separate; never pooled',
   'limitation':'Single repetition does not meet original three-repeat requirement'},indent=2),encoding='utf8')
  content=(OLD/'g1/runs.jsonl').read_bytes();rs=[json.loads(s) for s in content.decode().splitlines() if s.strip()]
  first=[r for r in rs if r['rep']==0]
  assert len(first)==105 and len({r['run_id'] for r in first})==105
  (OUT/'g1').mkdir();(OUT/'g1/runs.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in first),encoding='utf8')
  (OUT/'reuse.json').write_text(json.dumps({'source':str(OLD/'g1/runs.jsonl'),
   'source_sha256':hashlib.sha256(content).hexdigest(),'source_rows':len(rs),'reused_rep0_rows':105,
   'not_new_inference':True,'other_repetition_rows_not_pooled':len(rs)-105},indent=2),encoding='utf8')
  with sqlite3.connect(OLD/'tf.sqlite') as src,sqlite3.connect(OUT/'tf.sqlite') as dst:src.backup(dst)
  snapshot=OUT/'frozen-inputs';snapshot.mkdir()
  for source in plan['task_sources']:
   target=snapshot/source['path'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/source['path'],target)
  shutil.copy2(ROOT/'configs/models.yaml',snapshot/'models.yaml')
  shutil.copy2(Path(__file__),OUT/'driver.py')
 return tasks,profile,provenance

def run(stage,live=False,prepare=False):
 tasks,profile,provenance=setup(prepare)
 from typedflow.llm.ollama import OllamaAdapter
 if live:
  from gpu_guard import wait_cool,require_memory
  verify=OllamaAdapter._verify_identity;verify(OllamaAdapter(profile))
  def paced(self):
   wait_cool(70,'before held-out fresh inference',poll_seconds=5);require_memory(2);return verify(self)
  OllamaAdapter._verify_identity=paced
 if stage=='base':
  from typedflow.eval.base_run import grid
  result=grid(tasks,profile,OUT/'base',OUT/'rl.sqlite',reps=1,rates=(0.,.25),offline=not live)
  n=result['rows']
 else:
  from typedflow.catalog import load_domains
  from typedflow.eval.oracle import evaluate
  from typedflow.eval.run import run_grid,select_conditions
  from typedflow.eval.tables import build_tables
  from typedflow.experiments.moiz import MoizSystems
  from typedflow.experiments.pilot import open_cache
  cache=open_cache(OUT/'tf.sqlite',{'evidence_kind':'local_model_run','profile_sha256':fingerprint(profile.model_dump()),'fixture_sha256':None})
  adapter=MoizSystems(OllamaAdapter(profile,cache=cache,offline=not live),profile.model_dump(),'qwen35',
    load_domains(('common','crm','product','scheduling')),evaluate,provenance,evidence_kind='local_model_run')
  result=run_grid(adapter,tasks,select_conditions(stage,'qwen35',rates=(0.,.25)),OUT/stage,range(1),build_tables,
   {'frozen':True,'scope':'user_approved_450_single_rep','original_freeze':provenance['git_sha'],
    'reuse':'g1 rep0 copied unchanged; other repetitions excluded','access_mode':'live' if live else 'offline'})
  n=result['runs']
 assert n==COUNTS[stage]
 print(json.dumps({'stage':stage,'rows':n,'status':result['status']}),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--stage',choices=list(COUNTS),default='g1');p.add_argument('--allow-live',action='store_true');a=p.parse_args()
 run(a.stage,a.allow_live,a.prepare)
