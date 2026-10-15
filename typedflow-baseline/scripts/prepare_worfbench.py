"""Freeze a balanced structural-evaluation subset from a pinned WorfBench checkout.

Reads official data as data only; does not execute upstream code or invoke a model.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess

REVISION = "38a6455557128dffceae9a08ffd745f04a4a9d03"
FAMILIES = {
    "function_calling": ("toolbench", "toolalpaca"),
    "embodied_planning": ("alfworld", "webshop", "os"),
    "problem_solving": ("lumos",),
    "open_grounded_planning": ("wikihow",),
}
SEED = 4015
PER_FAMILY = 50


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def save_new_or_identical(path, content):
    if path.exists() and path.read_bytes() != content:
        raise ValueError(f"Refusing to overwrite a different artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def prepare(source, output):
    revision = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != REVISION:
        raise ValueError(f"Expected upstream revision {REVISION}, got {revision}")
    rng = random.Random(SEED)
    selected, provenance, candidates = [], [], {}
    for family in sorted(FAMILIES):
        pool = []
        for dataset in FAMILIES[family]:
            relative = f"gold_traj/{dataset}/graph_eval.json"
            raw = (source / relative).read_bytes()
            committed = subprocess.check_output(
                ["git", "-C", str(source), "show", f"HEAD:{relative}"]
            )
            if raw.replace(b"\r\n", b"\n") != committed.replace(b"\r\n", b"\n"):
                raise ValueError(f"Source differs from pinned commit: {relative}")
            records = json.loads(committed)
            provenance.append({"path": relative, "sha256": sha256(committed).hexdigest(), "count": len(records)})
            for record in records:
                if record["source"] != dataset or record["target"] != "graph":
                    raise ValueError(f"Unexpected source/target in {record['id']}")
                messages = record["conversations"]
                inputs = [m for m in messages if m["role"] in {"system", "user"}]
                references = [m["content"] for m in messages if m["role"] == "assistant"]
                if len(inputs) != 2 or len(references) != 1:
                    raise ValueError(f"Unexpected conversation layout: {record['id']}")
                pool.append({
                    "id": record["id"], "family": family, "source": dataset,
                    "source_path": relative, "source_record_sha256": sha256(encode(record)).hexdigest(),
                    "input_messages": inputs, "reference_workflow": references[0],
                })
        pool.sort(key=lambda r: r["id"])
        if len({r["id"] for r in pool}) != len(pool) or len(pool) < PER_FAMILY:
            raise ValueError(f"Insufficient unique candidates in {family}")
        candidates[family] = len(pool)
        selected.extend(sorted(rng.sample(pool, PER_FAMILY), key=lambda r: r["id"]))
    if len({r["id"] for r in selected}) != 200:
        raise ValueError("Expected exactly 200 distinct selected IDs")
    payload = b"".join((json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8") for r in selected)
    manifest = {
        "upstream_repository": "https://github.com/zjunlp/WorfBench",
        "upstream_revision": REVISION,
        "selection_seed": SEED,
        "sampling": "Families sorted lexicographically; stable source IDs sorted; Python random.Random(seed).sample; 50 per family",
        "selection_size": len(selected), "counts_by_family": dict(Counter(r["family"] for r in selected)),
        "counts_by_source": dict(Counter(r["source"] for r in selected)),
        "candidates_by_family": candidates,
        "family_mapping": FAMILIES,
        "excluded_held_out_sources": ["seal_tools", "intercodesql"],
        "source_files": sorted(provenance, key=lambda r: r["path"]),
        "selected_task_ids": [r["id"] for r in selected],
        "task_file": "evaluation_tasks.jsonl", "task_file_sha256": sha256(payload).hexdigest(),
        "status": "Selected and materialized only; model generation and WorfEval scoring have not been run",
        "protocol": "Send input_messages only to the model. Keep reference_workflow for scoring. No development tuning on this fixed evaluation set.",
        "license_note": "Upstream MIT license retained; underlying datasets are attributed in the upstream README and paper.",
    }
    save_new_or_identical(output / "evaluation_tasks.jsonl", payload)
    save_new_or_identical(output / "manifest.json", encode(manifest))
    license_bytes = subprocess.check_output(["git", "-C", str(source), "show", "HEAD:LICENSE"])
    save_new_or_identical(output / "LICENSE.upstream.txt", license_bytes)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "worfbench")
    args = parser.parse_args()
    result = prepare(args.source_dir.resolve(), args.output_dir.resolve())
    print(json.dumps({k: result[k] for k in ("upstream_revision", "selection_size", "counts_by_family", "counts_by_source", "task_file_sha256")}, indent=2))
