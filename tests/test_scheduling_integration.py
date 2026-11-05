"""Read-only local-ref integration: no branch merge or teammate source edits."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
REF = "origin/dev-raahim"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def test_shared_builder_and_oracle_with_all_three_domains(tmp_path):
    """Combine source only in scratch and run every case against the real oracle."""
    pytest.importorskip("sherpa_ai", reason="Requires the pinned Sherpa optional dependency")
    try:
        ref_sha = git("rev-parse", "--verify", REF).decode().strip()
    except subprocess.CalledProcessError:
        pytest.skip("Requires the existing local origin/dev-raahim ref; no fetch is attempted")
    checkout = tmp_path / "assembled"
    checkout.mkdir()
    shutil.copytree(ROOT / "typedflow", checkout / "typedflow", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copytree(ROOT / "data/tasks/crm", checkout / "data/tasks/crm")
    paths = git("ls-tree", "-r", "--name-only", REF, "--", "typedflow").decode().splitlines()
    selected = [path for path in paths if (
        path.startswith("typedflow/catalog/domains/product/")
        or path.startswith("typedflow/tasks/templates/product_")
        or (path.startswith("typedflow/baselines/manual/product_") and path.endswith(".json"))
        or path in {"typedflow/tasks/product_builder.py", "typedflow/tasks/build_tasks.py",
                    "typedflow/eval/__init__.py", "typedflow/eval/oracle.py"})]
    hashes = {}
    for relative in selected:
        content = git("show", f"{REF}:{relative}")
        target = checkout / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        hashes[relative] = hashlib.sha256(content).hexdigest()
    evidence = tmp_path / "integration-evidence.json"
    script = tmp_path / "verify_assembled.py"
    script.write_text('''
import sys,json
from pathlib import Path
from unittest.mock import patch
root=Path(sys.argv[1]);sys.path.insert(0,str(root))
with patch('nltk.download',return_value=False):
    from typedflow.runtime.agent import run_workflow
from typedflow.tasks.build_tasks import main
from typedflow.catalog import load_domains
from typedflow.eval.oracle import evaluate
from typedflow.tasks.scheduling_builder import manual_for_task
catalog=load_domains(('common','crm','product','scheduling','toy_weather'))
out=root/'rebuilt'
assert main(['--domains','crm','product','scheduling','--out-dir',str(out)])==0
all_tasks=[json.loads(line) for domain in ('crm','product','scheduling') for split in ('dev','test')
           for line in (out/domain/(split+'.jsonl')).read_text(encoding='utf-8').splitlines()]
assert len(all_tasks)==75 and len({t['task_id'] for t in all_tasks})==75
assert sum(t['split']=='test' for t in all_tasks)==60
assert sum(not t['feasible'] for t in all_tasks)==6
assert sum(1 for domain in ('crm','product','scheduling') for p in
           (root/'typedflow/baselines/manual').glob(domain+'_*.json'))==15
runs=[]
for task in all_tasks:
    if task['domain']=='scheduling':
        spec=manual_for_task(task)
    else:
        spec=json.loads((root/'typedflow/baselines/manual'/(task['domain']+'_'+task['template']+'.json')).read_text())
        required={t['action']['tool'] for t in spec['transitions'] if 'action' in t}
        if not required<=set(task['allowed_tools']):
            spec={'spec_version':'tfsm/1','inputs':spec['inputs'],'initial':'start',
                  'states':[{'name':'start'},{'name':'abstain','terminal':'abstained'}],
                  'transitions':[{'id':'missing','trigger':'missing','source':'start','dest':'abstain'}],
                  'output':{'ref':'unused'}}
    result=run_workflow(spec,task['inputs'],task=task,catalog=catalog)
    verdict=evaluate(task,result.terminal,result.final_output,result.final_store)
    assert verdict.passed,(task['task_id'],verdict.errors,result.to_dict())
    runs.append({'task_id':task['task_id'],'oracle_pass':verdict.passed,'result':result.to_dict()})
Path(sys.argv[2]).write_text(json.dumps({'evidence_type':'assembled_branch_integration_sanity',
    'tasks':75,'test_tasks':60,'manual_workflows':15,'oracle_passes':len(runs),'runs':runs},indent=2),encoding='utf-8')
print(json.dumps({'tasks':75,'test_tasks':60,'manual_workflows':15,'oracle_passes':len(runs)}))
''', encoding="utf-8")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([sys.executable, str(script), str(checkout), str(evidence)],
                            cwd=checkout, env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    summary = json.loads(result.stdout.splitlines()[-1])
    assert summary == {"tasks": 75, "test_tasks": 60, "manual_workflows": 15, "oracle_passes": 75}
    record = json.loads(evidence.read_text(encoding="utf-8"))
    record["provenance"] = {"dev_moiz_base_head": git("rev-parse", "HEAD").decode().strip(),
                            "raahim_ref": REF, "raahim_sha": ref_sha, "raahim_file_sha256": hashes,
                            "source_note": "Current working tree plus selected unmodified local-ref files; no branch merge"}
    evidence.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
