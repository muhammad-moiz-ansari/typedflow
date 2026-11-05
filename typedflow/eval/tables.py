"""Rebuild executable-track summaries and CSV from recorded runs, offline."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

from typedflow.eval.metrics import summarise
from typedflow.eval.stats import paired_bootstrap


def build_tables(rows: list[dict], directory: Path) -> dict:
    """Use explicit condition ids so budget caps/ablations are never pooled."""
    if not rows or len({r["run_id"] for r in rows}) != len(rows):
        raise ValueError("expected nonempty runs with unique run ids")
    groups = defaultdict(list)
    for row in rows:
        groups[row["condition_id"]].append(row)
    summary = {}
    for condition, records in sorted(groups.items()):
        for field in ("exp_id", "system", "model", "representation", "fault_rate"):
            if len({r[field] for r in records}) != 1:
                raise ValueError(f"{condition}: mixed {field} in one condition")
        values = [{"task_id": r["task_id"], "rep": r["rep"],
                   "success": int(r["outcome"]["oracle_pass"])} for r in records]
        zeros = [{**r, "success": 0} for r in values]
        ci = paired_bootstrap(values, zeros, "success")
        summary[condition] = {**{k: records[0][k] for k in (
            "exp_id", "system", "model", "representation", "fault_rate")},
            "metrics": summarise(records), "task_success_ci": ci}
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    columns = ["condition_id", "system", "model", "fault_rate", "runs", "task_success",
               "ci_low", "ci_high", "recovery_rate", "unsafe_completion", "mean_tool_calls",
               "mean_recovery_tokens"]
    with (directory / "conditions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for condition, data in summary.items():
            m, ci = data["metrics"], data["task_success_ci"]
            writer.writerow({"condition_id": condition, "system": data["system"],
                             "model": data["model"], "fault_rate": data["fault_rate"],
                             **{k: m[k] for k in ("runs", "task_success", "recovery_rate", "unsafe_completion")},
                             "ci_low": ci["ci_low"], "ci_high": ci["ci_high"],
                             "mean_tool_calls": m["mean_cost"]["tool_calls"],
                             "mean_recovery_tokens": m["mean_cost"]["recovery_tokens"]})
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    rows = [json.loads(line) for line in args.runs.read_text(encoding="utf-8").splitlines() if line.strip()]
    build_tables(rows, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
