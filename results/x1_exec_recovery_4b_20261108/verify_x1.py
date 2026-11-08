"""Offline re-run of X1 from the cache: outcomes must equal the recorded ones with zero fresh inference."""
import json, sys
from pathlib import Path
m = sys.argv[1]
sys.argv = ['run_x1.py', '--model', m]
OUTDIR = Path.cwd() / f'results/x1_exec_recovery_{m}_20261108'
rows = {(r['task_id'], r['spec_sha256'], r['policy'], r['fault_rate'], r['fault_rep']): r
        for r in map(json.loads, (OUTDIR / 'runs.jsonl').read_text(encoding='utf-8').splitlines())}
# run the driver into a throwaway copy of the directory so the original evidence is untouched
import shutil, tempfile
tmp = Path(tempfile.mkdtemp())
shutil.copy2(OUTDIR / 'tf.sqlite', tmp / 'tf.sqlite')
src = Path('tmp/run_x1.py').read_text(encoding='utf-8').replace("OUT = ROOT / f'results/x1_exec_recovery_{args.model}_20261108'", f"OUT = Path(r'{tmp.as_posix()}')")
src = src.replace("shutil.copy2(Path(__file__), OUT / 'driver.py')", "pass").replace("p.write_text(json.dumps(ident, indent=2), encoding='utf8')", "pass")
exec(compile(src, 'run_x1_offline', 'exec'))
new = {(r['task_id'], r['spec_sha256'], r['policy'], r['fault_rate'], r['fault_rep']): r
       for r in map(json.loads, (tmp / 'runs.jsonl').read_text(encoding='utf-8').splitlines())}
bad = [k for k in rows if k not in new or new[k]['oracle_pass'] != rows[k]['oracle_pass'] or new[k]['terminal'] != rows[k]['terminal']
       or new[k]['faults_realised'] != rows[k]['faults_realised'] or new[k]['recovery_decisions'] != rows[k]['recovery_decisions']]
fresh = sum(1 for r in new.values() for c in r['llm_calls'] if not c.get('cache_hit'))
print(json.dumps({'model': m, 'rows': len(rows), 'replayed': len(new), 'mismatches': len(bad), 'fresh_model_calls': fresh}))
