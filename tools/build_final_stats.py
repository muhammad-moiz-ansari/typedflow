"""Collect every held-out run into one set of flat files (no model, no inference; reads committed evidence only).

Writes results/final_stats_20261108/:
  all_rows.csv                one line per observation (every row of every held-out run, invalid rows included)
  summary_by_condition.csv    correct / attempted / invalid / realized faults / recovery decisions per group
  README.md                   how to read them
Run:  python tools/build_final_stats.py
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = RES / "final_stats_20261108"

# (folder, model label, task set, repetition label for rows that carry none)
RUNS = [
    ("heldout420_20261107", "qwen3.5:4b", "subset15"),
    ("heldout_rep1_20261108", "qwen3.5:4b", "subset15"),
    ("heldout_rep2_20261108", "qwen3.5:4b", "subset15"),
    ("heldout_rl_20261108", "qwen3.5:4b", "subset15"),
    ("heldout_rl_reps_20261108", "qwen3.5:4b", "subset15"),
    ("heldout_rest45_4b_20261108", "qwen3.5:4b", "rest45"),
    ("heldout_8b_20261108", "qwen3:8b", "subset15"),
    ("heldout_8b_rep1_20261108", "qwen3:8b", "subset15"),
    ("heldout_8b_rep2_20261108", "qwen3:8b", "subset15"),
    ("heldout_8b_base_20261108", "manual (no model)", "subset15"),
    ("heldout_rest45_8b_20261108", "qwen3:8b", "rest45"),
]


def passed(row):
    if isinstance(row.get("outcome"), dict):
        return bool(row["outcome"].get("oracle_pass"))
    if isinstance(row.get("oracle"), dict):
        return bool(row["oracle"].get("passed"))
    return None


def system(row):
    return row.get("system") or (row.get("condition") or {}).get("system")


def main():
    rows = []
    for folder, model, tasks in RUNS:
        base = RES / folder
        if not base.exists():
            print("missing", folder)
            continue
        for path in sorted(base.rglob("runs.jsonl")):
            if {"verified-replay", "rl-replay", "replay"} & set(path.parts):
                continue
            stage = "base" if path.parent == base else path.parent.name
            for line in path.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                rows.append({
                    "folder": folder, "stage": stage, "model": model, "task_set": tasks,
                    "system": system(r), "task_id": r["task_id"], "rep": r.get("rep"),
                    "fault_rate": r.get("fault_rate"), "oracle_pass": passed(r),
                    "experiment_valid": r.get("experiment_valid"),
                    "faults_realised": len(r.get("faults_realised") or []),
                    "recovery_decisions": len(r.get("recovery_decisions") or []),
                })
    OUT.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0])
    with open(OUT / "all_rows.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    agg = defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in rows:
        k = (r["model"], r["task_set"], r["stage"] if r["stage"] != "rl" else "rl", r["system"], r["fault_rate"], r["rep"], r["folder"])
        a = agg[k]
        a[0] += 1
        a[1] += bool(r["oracle_pass"])
        a[2] += r["experiment_valid"] is False
        a[3] += r["faults_realised"]
        a[4] += r["recovery_decisions"]
    with open(OUT / "summary_by_condition.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "task_set", "stage", "system", "fault_rate", "rep", "folder",
                    "attempted", "correct", "invalid_rows", "faults_realised", "recovery_decisions"])
        for k, a in sorted(agg.items(), key=str):
            w.writerow([*k, *a])
    print(len(rows), "rows,", len(agg), "groups ->", OUT)


if __name__ == "__main__":
    main()
