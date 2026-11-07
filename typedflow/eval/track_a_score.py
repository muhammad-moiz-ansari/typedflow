"""Run the unchanged official scorer on CPU with pinned local model verification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from typedflow.eval import track_a, worfbench


def invoke_official(repo, directory, *, model, python):
    """Portable CLI wrapper; official node_eval splits output paths on '/'."""
    worfbench.verify_upstream(repo)
    repo, directory = repo.resolve(), directory.resolve()
    scores = {}
    for mode in ('node', 'graph'):
        target = directory / f'official_{mode}.json'
        subprocess.run([python, (repo / 'node_eval.py').as_posix(), '--task', 'eval_workflow',
            '--gold_path', (directory / 'gold.json').as_posix(),
            '--pred_path', (directory / 'pred.json').as_posix(), '--eval_model', model,
            '--eval_type', mode, '--eval_output', target.as_posix()], cwd=repo, check=True)
        scores[mode] = json.loads(target.read_text(encoding='utf-8'))
    record = {'upstream_sha': worfbench.UPSTREAM_SHA, 'matching_model': model,
              'matching_threshold': 0.6, 'scores': scores,
              'input_sha256': {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                               for name in ('gold.json', 'pred.json')}}
    track_a.write_json(directory / 'scoring_provenance.json', record)
    return record


def verify_model(manifest_path, snapshot=None):
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['model'] != 'sentence-transformers/all-mpnet-base-v2':
        raise ValueError('Official matching model must be all-mpnet-base-v2')
    snapshot = (snapshot or Path(manifest['snapshot'])).resolve()
    if snapshot.name != manifest['revision'] or len(manifest['revision']) != 40:
        raise ValueError('Matching model revision differs')
    if 'model.safetensors' not in manifest['files_sha256']:
        raise ValueError('Missing pinned model weights')
    for relative, digest in manifest['files_sha256'].items():
        path = (snapshot / relative).resolve()
        if not path.is_relative_to(snapshot) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Matching-model checksum differs: {relative}')
    return snapshot, manifest


def verify_details(directory, expected):
    index = json.loads((directory / 'task-index.json').read_text())
    rows = [json.loads(s) for s in (directory / 'per-task-scores.jsonl').read_text().splitlines()]
    if (len(rows) != len(index) or not rows or any(r['status'] != 'complete' for r in rows)
            or [(r['task_id'], r['rep'], r['system']) for r in rows] !=
               [(r['task_id'], r['rep'], r['system']) for r in index]):
        raise ValueError('Incomplete or misaligned per-task official scores')
    for mode in ('node', 'graph'):
        for metric in ('precision', 'recall', 'f1_score'):
            mean = sum(r[mode][metric] for r in rows) / len(rows)
            if abs(mean - expected[mode][metric]) > 1e-6:
                raise ValueError('Per-task official scores do not reproduce the official CLI mean')
    return {'rows': len(rows), 'official_cli_means_match': True}


def score(data, runs, output, upstream, model_manifest, *, snapshot=None, python=sys.executable, by_family=False, per_task=False):
    worfbench.verify_upstream(upstream)
    model, provenance = verify_model(model_manifest, snapshot)
    directories = track_a.export(data, runs, output)
    if by_family:
        rows = [json.loads(s) for s in (runs / 'runs.jsonl').read_text(encoding='utf-8').splitlines()]
        selected_ids = {r['task_id'] for r in rows}
        tasks = [t for t in worfbench.load_frozen(data) if t['id'] in selected_ids]
        for directory in list(directories):
            system, rep_text = directory.name.split('-rep')
            for family in sorted({t['family'] for t in tasks}):
                subset = [t for t in tasks if t['family'] == family]
                ids = {t['id'] for t in subset}
                condition = [r for r in rows if r['system'] == system and r['rep'] == int(rep_text)
                             and r['task_id'] in ids]
                target = directory / family
                worfbench.export_official_inputs(subset, condition, target)
                directories.append(target)
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    os.environ['OMP_NUM_THREADS'] = '2'
    os.environ['MKL_NUM_THREADS'] = '2'
    results = []
    for directory in directories:
        try:
            scores = invoke_official(upstream, directory, model=str(model), python=python)
            row = {'condition': directory.relative_to(output).as_posix(), 'status': 'complete', **scores}
            if per_task and directory.parent == output:
                identity = json.loads((runs / 'identity.json').read_text())
                tasks = [t for t in worfbench.load_frozen(data) if t['id'] in identity['task_ids']]
                system, rep_text = directory.name.split('-rep')
                track_a.write_json(directory / 'task-index.json', [
                    {'task_id': t['id'], 'family': t['family'], 'system': system, 'rep': int(rep_text)} for t in tasks])
                try:
                    subprocess.run([python, str(track_a.ROOT / 'tools/track_a_official_details.py'),
                        '--upstream', str(upstream.resolve()), '--directory', str(directory.resolve()),
                        '--model', str(model)], check=True)
                    row['per_task'] = verify_details(directory, scores['scores'])
                except (subprocess.CalledProcessError, OSError, ValueError) as exc:
                    row['per_task'] = {'status': 'failed', 'error': str(exc)}
        except (subprocess.CalledProcessError, OSError, ValueError) as exc:
            row = {'condition': directory.relative_to(output).as_posix(), 'status': 'failed', 'error': str(exc)}
            track_a.write_json(directory / 'scoring_failure.json', row)
        results.append(row)
        # Save even if a later official condition fails; never fabricate its score.
        track_a.write_json(output / 'official-scores.json', {
            'device': 'cpu', 'official_upstream_sha': worfbench.UPSTREAM_SHA,
            'matching_model': provenance, 'conditions': results,
            'complete': len(results) == len(directories) and all(r['status'] == 'complete' for r in results)})
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=track_a.ROOT / 'typedflow-baseline/data/worfbench')
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--runs-dir', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--matching-manifest', type=Path, required=True)
    parser.add_argument('--snapshot', type=Path, help='Relocated cache snapshot, with identical revision and checksums')
    parser.add_argument('--python', default=sys.executable, help='Isolated official scorer Python')
    parser.add_argument('--by-family', action='store_true', help='Also score each family separately with the official CLI')
    parser.add_argument('--skip-per-task', action='store_true', help='Skip official per-task logging/cross-checking')
    args = parser.parse_args(argv)
    results = score(args.data, args.runs_dir, args.out_dir, args.upstream, args.matching_manifest,
                    snapshot=args.snapshot, python=args.python, by_family=args.by_family, per_task=not args.skip_per_task)
    return 0 if all(r['status'] == 'complete' for r in results) else 2


if __name__ == '__main__':
    raise SystemExit(main())
