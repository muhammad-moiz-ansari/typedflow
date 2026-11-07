"""Preserve completed reduced Track A and superseded attempt without mixing them."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
OLD = ROOT / 'results/track_a_full_20261107'
from typedflow.eval.track_a import source_identity
from typedflow.eval.track_a_audit import audit, compare
summary = {'scope': '200 tasks x S0/S1 x two models x one repetition', 'models': {}}
for model in ('qwen35', 'qwen3'):
    runs, replay = HERE / (model + '-runs'), HERE / (model + '-replay')
    identity = json.loads((runs / 'identity.json').read_text())
    assert identity['sources'] == source_identity()
    checked = audit(runs, ROOT / 'typedflow-baseline/data/worfbench')
    assert not checked['errors'] and checked['complete']
    checked['replay'] = compare(runs, replay)
    official = HERE / (model + '-official/official-scores.json')
    checked['official'] = json.loads(official.read_text()) if official.exists() else {
        'complete': False, 'reason': 'Four provider-invalid length observations; formal scoring blocked'}
    summary['models'][model] = checked
shutil.copyfile(ROOT / 'tmp/track-a-reduced-orchestration.log', HERE / 'orchestration.txt')
shutil.copyfile(ROOT / 'results/track_a_20261107/matching-model.json', HERE / 'matching-model.json')
shutil.copyfile(ROOT / 'results/track_a_20261107/scorer-environment.txt', HERE / 'scorer-environment.txt')
(HERE / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
(OLD / 'reduction-stop.json').write_text(json.dumps({'status': 'superseded_by_user_authorized_reduction',
    'replacement': 'results/track_a_reduced_20261107', 'original_rows_and_cache_preserved': True}, indent=2), encoding='utf-8')
files = [p for folder in (HERE, OLD) for p in folder.rglob('*') if p.is_file()
         and p.suffix in ('.json', '.jsonl', '.md', '.py', '.ps1', '.txt', '.log')
         and p.name != 'raw-snapshot-manifest.json']
files += [ROOT / p for p in source_identity()]
files += [ROOT / p for p in ('typedflow/eval/track_a_score.py', 'typedflow/eval/track_a_audit.py',
    'tools/track_a_official_details.py', 'tools/track_a_live.py', 'tools/run_track_a_full.ps1')]
manifest = {}
with zipfile.ZipFile(HERE / 'raw-snapshots.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        content = path.read_bytes()
        archive.writestr(name, content)
        manifest[name] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
(HERE / 'raw-snapshot-manifest.json').write_text(json.dumps({'files': manifest,
    'caches': {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
               for folder in (HERE, OLD) for p in folder.glob('*.sqlite')}}, indent=2), encoding='utf-8')
print(json.dumps({k: {'rows': v['rows'], 'errors': v['errors'], 'provider_invalid': v['provider_invalid'],
                     'replayed': v['replay']['identical_observations']} for k, v in summary['models'].items()}))
