"""Package raw pilot evidence and exact source bytes; run from repo root."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
logs = {
    'track-a-primary-guard.log': 'primary-guard.txt',
    'track-a-secondary-guard.log': 'secondary-guard.txt',
    'track-a-official-primary.log': 'initial-windows-scoring-failure.txt',
    'track-a-official-primary-portable.log': 'primary-official.txt',
    'track-a-official-secondary.log': 'secondary-official.txt',
    'track-a-full-tests.log': 'regression-tests.txt',
}
for source, target in logs.items():
    shutil.copyfile(ROOT / 'tmp' / source, HERE / target)
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
provenance = {'implementation_commit': commit, 'pilot_observations': 48,
              'replay_duplicates': 48, 'provider_invalid': 0, 'official_scoring': 'unchanged pinned upstream CLI',
              'full_grid': 'separately authorized/running; not part of these pilot counts',
              'canonical_models_unchanged': True, 'api_charges_usd': 0}
(HERE / 'pilot-provenance.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')
files = [p for p in HERE.rglob('*') if p.is_file() and p.suffix in {'.py', '.json', '.jsonl', '.md', '.txt'}
         and p.name != 'raw-snapshot-manifest.json']
files += [ROOT / p for p in (
    'typedflow/eval/track_a.py', 'typedflow/eval/track_a_audit.py', 'typedflow/eval/track_a_score.py',
    'typedflow/eval/worfbench.py', 'typedflow/validator/worfbench.py', 'typedflow/llm/ollama.py',
    'typedflow/llm/cache.py', 'typedflow/llm/profiles.py', 'tools/prepare_track_a_scorer.py',
    'tools/track_a_live.py', 'tools/track_a_prompt_budget.py', 'tools/summarize_track_a.py',
    'tools/run_track_a_full.ps1', 'tests/test_track_a_runner.py', 'tests/test_track_a_scoring.py',
    'requirements-track-a.txt', 'docs/TRACK_A.md')]
manifest = {}
with zipfile.ZipFile(HERE / 'raw-snapshots.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        content = path.read_bytes()
        archive.writestr(name, content)
        manifest[name] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
cache_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.sqlite')}
(HERE / 'raw-snapshot-manifest.json').write_text(json.dumps({'files': manifest, 'caches': cache_hashes}, indent=2), encoding='utf-8')
print(json.dumps({'raw_files': len(files), 'caches': len(cache_hashes), 'implementation_commit': commit}))
