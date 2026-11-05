"""Audit an emitted ``runs.jsonl`` against the integrated record contract (item I3).

Reads the evidence only: no model, no cache, no runtime. Every row is accounted
for; rows flagged ``experiment_valid: false`` are counted and listed, never
dropped. Exit status is 1 when any *error* finding exists.

    python -m typedflow.eval.audit results/pilot/g1-qwen35/runs.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SHA256 = re.compile(r"^[0-9a-f]{64}$")
REQUIRED = ("run_id", "condition_id", "task_id", "rep", "seed", "decoding_seed", "experiment_valid",
            "evidence_kind", "prompt_sha256", "task_sha256", "cost", "llm_calls", "model_profile",
            "provenance", "outcome", "faults_realised", "faults_rejected", "recovery_decisions",
            "spec_versions", "trace", "generation")


def load_rows(path: Path) -> list[dict]:
    """Read JSONL; a malformed line is an error, not something to skip."""
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: malformed JSON ({exc.msg})") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{number}: a run record must be a JSON object")
        rows.append(row)
    return rows


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def audit_row(row: dict) -> list[tuple[str, str]]:
    """Findings for one row as ``(severity, message)`` pairs."""
    out: list[tuple[str, str]] = []
    err = lambda message: out.append(("error", message))  # noqa: E731
    warn = lambda message: out.append(("warn", message))  # noqa: E731
    missing = [key for key in REQUIRED if key not in row]
    if missing:
        err(f"missing fields: {', '.join(missing)}")
        return out

    if not isinstance(row["task_sha256"], str) or not SHA256.match(row["task_sha256"]):
        err("task_sha256 is not a SHA-256 hex digest")
    generate = (row["prompt_sha256"] or {}).get("generate")
    if generate is not None and not SHA256.match(str(generate)):
        err("prompt_sha256.generate is not a SHA-256 hex digest")
    provenance = row["provenance"] or {}
    for key in ("git_sha", "sherpa_sha", "source_sha256"):
        if not provenance.get(key):
            err(f"provenance.{key} is missing")
    if provenance.get("git_dirty"):
        warn("run recorded from a dirty working tree (not allowed for frozen runs)")

    profile = row["model_profile"] or {}
    if not SHA256.match(str(profile.get("digest", ""))):
        err("model_profile.digest is missing or not a full SHA-256 digest")
    if _is_int(profile.get("seed_base")) and _is_int(row["rep"]) and row["decoding_seed"] != profile["seed_base"] + row["rep"]:
        err(f"decoding_seed {row['decoding_seed']} != seed_base + rep ({profile['seed_base']} + {row['rep']})")

    cost, calls = row["cost"] or {}, row["llm_calls"] or []
    complete = cost.get("usage_complete")
    if not isinstance(complete, bool):
        err("cost.usage_complete must be a boolean")
    token_known = all(_is_int(c.get("in_tokens")) and _is_int(c.get("out_tokens")) for c in calls)
    if complete is True and not token_known:
        err("usage_complete is true but a call has missing token counts (unknown must not become zero)")
    if complete is False and token_known and calls:
        warn("usage_complete is false although every call reports tokens")
    if complete is True and calls:
        for key, field in (("in_tokens", "in_tokens"), ("out_tokens", "out_tokens")):
            total = sum(c.get(field) or 0 for c in calls)
            if cost.get(key) != total:
                err(f"cost.{key}={cost.get(key)} != sum over llm_calls ({total})")
        for key, field in (("inference_in_tokens", "in_tokens"), ("inference_out_tokens", "out_tokens")):
            fresh = sum(c.get(field) or 0 for c in calls if not c.get("cache_hit"))
            if cost.get(key) != fresh:
                err(f"cost.{key}={cost.get(key)} != sum over fresh (non-cache) calls ({fresh})")
    if any(c.get("error") for c in calls) and row.get("generation", {}).get("status") == "ok":
        warn("a model call reported an error although generation status is ok")

    if (row.get("fault_rate") or 0) == 0 and (row["faults_realised"] or row["faults_rejected"]):
        err("faults recorded at fault_rate 0")
    versions = [v.get("version") for v in row["spec_versions"] or []]
    if versions and versions != list(range(len(versions))):
        err(f"spec_versions are not consecutive from 0: {versions}")
    if row["experiment_valid"] is not True:
        warn("experiment_valid is false (kept in the evidence, excluded from valid-run counts)")
    return out


def audit(rows: list[dict]) -> dict:
    """Audit all rows plus cross-row identity, pairing and sharing rules."""
    findings: list[dict] = []

    def add(severity, run_id, message):
        findings.append({"severity": severity, "run_id": run_id, "message": message})

    for row in rows:
        for severity, message in audit_row(row):
            add(severity, row.get("run_id"), message)

    ids = Counter(r.get("run_id") for r in rows)
    for run_id, count in ids.items():
        if count > 1:
            add("error", run_id, f"run_id appears {count} times (identity collision)")
    keys = Counter((r.get("condition_id"), r.get("task_id"), r.get("rep")) for r in rows)
    for key, count in keys.items():
        if count > 1:
            add("error", None, f"(condition, task, rep)={key} appears {count} times")

    by_plan: dict = defaultdict(list)
    seeds: dict = defaultdict(set)
    for r in rows:
        if r.get("initial_plan_id"):
            by_plan[r["initial_plan_id"]].append(r)
        seeds[(r.get("task_id"), r.get("decoding_seed"))].add(r.get("rep"))
    for plan_id, group in by_plan.items():
        if len({(g.get("task_id"), g.get("rep")) for g in group}) > 1:
            add("error", None, f"initial_plan_id {plan_id[:12]} is shared across different tasks/repetitions")
    for (task, seed), reps in seeds.items():
        if len(reps) > 1:
            add("error", None, f"task {task}: repetitions {sorted(reps)} share decoding_seed {seed} (not independent)")

    counts = Counter(f["severity"] for f in findings)
    return {
        "rows": len(rows),
        "valid_rows": sum(1 for r in rows if r.get("experiment_valid") is True),
        "invalid_rows": [r.get("run_id") for r in rows if r.get("experiment_valid") is not True],
        "rows_by_condition": dict(Counter((r.get("condition") or {}).get("system") for r in rows)),
        "errors": counts["error"], "warnings": counts["warn"], "findings": findings,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", type=Path, help="runs.jsonl emitted by typedflow.eval.run")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)
    try:
        report = audit(load_rows(args.runs))
    except (OSError, ValueError) as exc:
        print(f"audit failed: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['rows']} rows, {report['valid_rows']} experiment-valid, "
              f"{report['errors']} errors, {report['warnings']} warnings")
        print("rows by system:", report["rows_by_condition"])
        for f in report["findings"]:
            print(f"  [{f['severity']}] {str(f['run_id'])[:12]}: {f['message']}")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
