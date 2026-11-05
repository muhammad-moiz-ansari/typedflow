"""Declared Track B metrics; undefined conditional rates are None, never zero."""
from __future__ import annotations

from collections import defaultdict
from statistics import mean


def _rate(rows, predicate):
    return mean(bool(predicate(r)) for r in rows) if rows else None


def summarise(rows: list[dict]) -> dict:
    """Aggregate one condition. Generation status must be logged explicitly.

    Each row adds `generation: {parse_valid, contract_valid, regenerated}` and
    `outcome.runtime_failure` to the CONTEXT run record. Missing required fields
    raise rather than being silently counted as negative observations.
    """
    if len({r["run_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate run ids")
    success = lambda r: r["outcome"]["oracle_pass"]
    abstained = lambda r: r["outcome"]["terminal"] == "abstained"
    feasible = [r for r in rows if r["feasible"]]
    infeasible = [r for r in rows if not r["feasible"]]
    faulted = [r for r in rows if r["faults_realised"] and r["recoverable"]]
    zero_fault = [r for r in rows if r["fault_rate"] == 0]
    fault_classes = sorted({f["class"] for r in rows for f in r["faults_realised"]})
    result = {
        "runs": len(rows),
        "parse_rate": _rate(rows, lambda r: r["generation"]["parse_valid"]),
        "contract_valid_rate": _rate(rows, lambda r: r["generation"]["contract_valid"]),
        "regen_rate": _rate(rows, lambda r: r["generation"]["regenerated"]),
        "executable_rate": _rate(zero_fault, lambda r: (
            r["outcome"]["terminal"] in {"success", "abstained"}
            and not r["outcome"]["runtime_failure"])),
        "task_success": _rate(rows, success),
        "recovery_rate": _rate(faulted, success),
        "correct_abstention": _rate(infeasible, abstained),
        "false_abstention": _rate(feasible, abstained),
        "unsafe_completion": _rate(rows, lambda r: (
            r["outcome"]["terminal"] == "success" and not success(r))),
        "recovery_by_class": {},
        "realised_fault_counts": {},
    }
    for kind in fault_classes:
        relevant = [r for r in faulted if any(f["class"] == kind for f in r["faults_realised"])]
        result["recovery_by_class"][kind] = {"runs": len(relevant), "rate": _rate(relevant, success)}
        result["realised_fault_counts"][kind] = sum(
            f["class"] == kind for r in rows for f in r["faults_realised"])
    costs = ("in_tokens", "out_tokens", "usd", "tool_calls", "repair_calls",
             "recovery_tokens", "wall_ms", "patch_ops", "recomputed_transitions")
    result["mean_cost"] = {key: mean(r["cost"][key] for r in rows) if rows else None
                           for key in costs}
    result["mean_cost"]["spec_versions"] = mean(len(r["spec_versions"]) for r in rows) if rows else None
    purposes = sorted({p for r in rows for p in r["cost"]["llm_calls_by_purpose"]})
    result["llm_calls_by_purpose"] = {p: sum(r["cost"]["llm_calls_by_purpose"].get(p, 0)
                                                  for r in rows) for p in purposes}
    return result


def breakdown(rows: list[dict], field: str) -> dict:
    """Return separate summaries; callers choose domain/difficulty/model/branch."""
    groups = defaultdict(list)
    for row in rows:
        groups[row[field]].append(row)
    return {key: summarise(value) for key, value in groups.items()}
