"""Per-task output from unchanged pinned official WorfEval functions, on CPU.

Run in the isolated scorer environment. The main scorer cross-checks these
means against the unchanged official CLI before permitting paired statistics.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--model', required=True)
    args = parser.parse_args()
    repo, directory = args.upstream.resolve(), args.directory.resolve()
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=repo, text=True).strip()
    if sha != '38a6455557128dffceae9a08ffd745f04a4a9d03' or dirty:
        raise ValueError('Official scorer source changed')
    sys.path.insert(0, str(repo))
    spec = importlib.util.spec_from_file_location('pinned_official_worfbench', repo / 'node_eval.py')
    official = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(official)
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(args.model, device='cpu', local_files_only=True)
    gold = json.loads((directory / 'gold.json').read_text(encoding='utf-8'))
    pred = json.loads((directory / 'pred.json').read_text(encoding='utf-8'))
    index = json.loads((directory / 'task-index.json').read_text(encoding='utf-8'))
    if not len(gold) == len(pred) == len(index):
        raise ValueError('Task/score inputs are not aligned')
    failed = False
    with (directory / 'per-task-scores.jsonl').open('w', encoding='utf-8') as handle:
        for task, reference, prediction in zip(index, gold, pred):
            row = dict(task)
            try:
                reference_graph = official.workflow_to_graph_list(reference['conversations'][-1]['content'])
                prediction_graph = official.workflow_to_graph_list(prediction['workflow'])
                if prediction_graph == []:
                    # Exactly the official CLI's implicit zero contribution:
                    # it continues, but retains this item in the denominator.
                    zero = {'precision': 0.0, 'recall': 0.0, 'f1_score': 0.0}
                    node, graph = dict(zero), dict(zero)
                    row['official_empty_parse_contribution'] = True
                else:
                    node = official.t_eval_nodes(prediction_graph, reference_graph, model)
                    graph = official.t_eval_graph(prediction_graph, reference_graph, model)
                row.update(status='complete', node={k: float(v) for k, v in node.items()},
                           graph={k: float(v) for k, v in graph.items()})
            except Exception as exc:
                row.update(status='failed', error=str(exc))
                failed = True
            handle.write(json.dumps(row, allow_nan=False) + '\n')
            handle.flush()
    return 2 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
