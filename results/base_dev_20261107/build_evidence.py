"""Audit and preserve final combined baseline dev evidence and exact bytes."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from typedflow.eval.base_run import compare, sources
from typedflow.llm.cache import canonical_key

HERE = Path(__file__).resolve().parent
proof = compare(HERE / 'comparison', HERE / 'replay')
identity = json.loads((HERE / 'comparison/identity.json').read_text())
assert identity['sources'] == sources()
rows = [json.loads(s) for s in (HERE / 'comparison/runs.jsonl').read_text().splitlines()]
assert len(rows) == len({r['run_id'] for r in rows}) == 90
for row in rows:
    assert row['run_id'] == canonical_key([identity, row['task_id'], row['system'], row['fault_rate'], row['rep']])
assert not any(not c['cache_hit'] for r in rows for c in r['llm_calls'])
(HERE / 'audit.json').write_text(json.dumps({'rows': 90, 'errors': [], 'replay': proof,
    'provider_or_target_invalid': sum(not r['experiment_valid'] for r in rows)}, indent=2), encoding='utf-8')
for name in ('base-focused.txt', 'base-final-regression.txt', 'base-comparison.log', 'base-comparison-replay.log'):
    if (ROOT / 'tmp' / name).exists():
        shutil.copyfile(ROOT / 'tmp' / name, HERE / (name.replace('.log', '.txt')))
files = [p for p in HERE.rglob('*') if p.is_file() and p.suffix in ('.json', '.jsonl', '.csv', '.txt', '.md', '.py')
         and p.name != 'raw-snapshot-manifest.json']
files += [ROOT / name for name in sources()]
files += [ROOT / 'docs/BASE_COMPARISON.md', ROOT / 'tests/test_base_runner.py']
manifest = {}
with zipfile.ZipFile(HERE / 'raw-snapshots.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        archive.writestr(name, data)
        manifest[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
(HERE / 'raw-snapshot-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(json.dumps({'rows': 90, 'audit_errors': 0, 'replay': proof}))
