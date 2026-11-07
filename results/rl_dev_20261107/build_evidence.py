"""Summarize separate R-L revisions and preserve exact evidence/source bytes."""
from collections import Counter, defaultdict
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
summary = {'evidence_kind': 'dev_only_not_confirmatory', 'revisions': {}}
for name in ('live', 'replay', 'parity-live', 'parity-replay', 'full-dev', 'full-dev-replay'):
    path = HERE / name / 'runs.jsonl'
    if not path.exists():
        continue
    rows = [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines()]
    from typedflow.llm.cache import canonical_key
    from typedflow.experiments.conditions import fingerprint
    identity = json.loads((path.parent / 'identity.json').read_text())
    assert len({r['run_id'] for r in rows}) == len(rows)
    for row in rows:
        assert row['run_id'] == canonical_key([identity, row['task_id'], row['fault_rate'], row['rep']])
        for call in row['llm_calls']:
            assert call['messages_sha256'] == fingerprint(call['messages'])
            assert call['rep'] == row['rep']
    groups = defaultdict(Counter)
    for row in rows:
        key = row['task_id'].split('_', 1)[0] + '/' + str(row['fault_rate'])
        group = groups[key]
        group['attempted'] += 1
        group['oracle_pass'] += row['oracle']['passed']
        group['abstained'] += row['terminal'] == 'abstained'
        group['logical_policy_calls'] += len(row['llm_calls'])
        group['tool_calls'] += len(row['tool_calls'])
    fresh = [c for r in rows for c in r['llm_calls'] if not c['cache_hit']]
    summary['revisions'][name] = {'rows': len(rows), 'oracle_pass': sum(r['oracle']['passed'] for r in rows),
        'provider_or_target_invalid': sum(not r['experiment_valid'] for r in rows),
        'fresh_calls': len(fresh), 'fresh_in_tokens': sum(r['usage']['inference_in_tokens'] for r in rows),
        'fresh_out_tokens': sum(r['usage']['inference_out_tokens'] for r in rows),
        'fresh_latency_ms': sum(c['latency_ms'] or 0 for c in fresh),
        'realised_faults': dict(Counter(f['class'] for r in rows for f in r['faults_realised'])),
        'groups': {key: dict(value) for key, value in groups.items()},
        'comparison_eligible': name not in ('live', 'replay'),
        'scope': 'full 15-task dev grid' if name.startswith('full-dev') else '3-task dev pilot'}
for source, destination in {
    'rl-focused-tests.txt': 'focused-tests.txt', 'rl-parity-tests.txt': 'parity-tests.txt',
    'rl-parity-regression-tests.txt': 'regression-tests.txt', 'rl-live-guard.log': 'initial-guard.txt',
    'rl-parity-guard.log': 'parity-guard.txt', 'rl-full-dev-guard.log': 'full-dev-guard.txt',
    'rl-full-dev-replay.log': 'full-dev-replay.txt', 'rl-final-focused-tests.txt': 'final-focused-tests.txt'}.items():
    if (ROOT / 'tmp' / source).exists():
        shutil.copyfile(ROOT / 'tmp' / source, HERE / destination)
summary['implementation_commit'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
summary['framework_versions'] = {p: importlib.metadata.version(p) for p in
    ('langgraph', 'langgraph-prebuilt', 'langgraph-checkpoint', 'langgraph-sdk', 'langchain-core')}
(HERE / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
from typedflow.eval.rl_run import source_identity
files = [p for p in HERE.rglob('*') if p.is_file() and p.suffix in ('.py', '.json', '.jsonl', '.md', '.txt')
         and p.name != 'raw-snapshot-manifest.json']
files += [ROOT / p for p in source_identity()]
files += [ROOT / p for p in ('tools/rl_live.py', 'requirements-rl.txt', 'docs/RL_BASELINE.md',
                            'tests/test_langgraph_baseline.py', 'tests/test_rl_runner.py')]
manifest = {}
with zipfile.ZipFile(HERE / 'raw-snapshots.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        content = path.read_bytes()
        archive.writestr(relative, content)
        manifest[relative] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
    original = subprocess.check_output(['git', 'show', 'abe657b:typedflow/baselines/langgraph_react.py'], cwd=ROOT)
    initial = json.loads((HERE / 'live/identity.json').read_text())
    assert hashlib.sha256(original).hexdigest() == initial['sources']['typedflow/baselines/langgraph_react.py']
    archive.writestr('original-pilot-source/langgraph_react.py', original)
    manifest['original-pilot-source/langgraph_react.py'] = {
        'bytes': len(original), 'sha256': hashlib.sha256(original).hexdigest()}
(HERE / 'raw-snapshot-manifest.json').write_text(json.dumps({'files': manifest,
    'caches': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.sqlite')}}, indent=2), encoding='utf-8')
print(json.dumps({key: {k: v for k, v in value.items() if k in ('rows', 'oracle_pass', 'fresh_calls', 'provider_or_target_invalid')}
                  for key, value in summary['revisions'].items()}))
