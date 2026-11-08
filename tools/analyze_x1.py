"""Summarize the exploratory X1 runs (recovery policies on plans that already pass fault-free).

Reads results/x1_exec_recovery_{4b,8b}_20261108/runs.jsonl; writes results/x1_summary_20261108/{summary.csv,paired.csv,decisions.csv,README.md}.
All statistics are descriptive; the paired comparison counts how often policy A passes where baseline E0 fails and the reverse,
on identical (plan, fault rate, fault repetition) cells, with an exact two-sided sign test.
"""
import csv
import json
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/x1_summary_20261108"
POL = ["E0", "E1", "E3", "TF", "TF-no-history"]


def sign_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def main():
    rows = []
    for m in ("4b", "8b"):
        p = ROOT / f"results/x1_exec_recovery_{m}_20261108/runs.jsonl"
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                r["m"] = m
                rows.append(r)
    OUT.mkdir(parents=True, exist_ok=True)
    g = defaultdict(list)
    for r in rows:
        g[(r["m"], r["fault_rate"], r["policy"])].append(r)
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "fault_rate", "policy", "runs", "passed", "runs_with_fault", "passed_given_fault",
                    "faults_realised", "recovery_decisions", "invalid_rows", "llm_calls", "tool_calls"])
        for (m, rate, pol), rs in sorted(g.items()):
            faulted = [r for r in rs if r["faults_realised"]]
            w.writerow([m, rate, pol, len(rs), sum(r["oracle_pass"] for r in rs), len(faulted),
                        sum(r["oracle_pass"] for r in faulted), sum(len(r["faults_realised"]) for r in rs),
                        sum(len(r["recovery_decisions"]) for r in rs), sum(not r["experiment_valid"] for r in rs),
                        sum(r["cost"]["llm_calls"] for r in rs), sum(r["cost"].get("tool_calls", 0) for r in rs)])
    cell = {(r["m"], r["task_id"], r["spec_sha256"], r["fault_rate"], r["fault_rep"], r["policy"]): r for r in rows}
    with open(OUT / "paired.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "fault_rate", "policy", "baseline", "cells", "both_pass", "policy_only", "baseline_only",
                    "both_fail", "sign_test_p", "cells_with_fault"])
        for m in ("4b", "8b"):
            for rate in (0.25, 0.5):
                for pol in POL[1:] + ["TF-vs-E3", "TF-vs-TFnh"]:
                    a, b = {"TF-vs-E3": ("TF", "E3"), "TF-vs-TFnh": ("TF", "TF-no-history")}.get(pol, (pol, "E0"))
                    n = both = ao = bo = neither = nf = 0
                    for (mm, tk, sp, rr, fr, pp), r in cell.items():
                        if mm != m or rr != rate or pp != a:
                            continue
                        o = cell.get((m, tk, sp, rr, fr, b))
                        if o is None:
                            continue
                        n += 1
                        nf += bool(r["faults_realised"] or o["faults_realised"])
                        x, y = r["oracle_pass"], o["oracle_pass"]
                        both += x and y
                        ao += x and not y
                        bo += y and not x
                        neither += (not x) and (not y)
                    if n:
                        w.writerow([m, rate, a, b, n, both, ao, bo, neither, round(sign_p(ao, bo), 4), nf])
    kinds = defaultdict(Counter)
    for r in rows:
        for d in r["recovery_decisions"]:
            kinds[(r["m"], r["policy"])][d["decision"]] += 1
        for d in r["faults_realised"]:
            kinds[(r["m"], "faults:" + r["policy"])][d["class"]] += 1
    with open(OUT / "decisions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "key", "kind", "count"])
        for (m, k), c in sorted(kinds.items()):
            for kind, n in sorted(c.items()):
                w.writerow([m, k, kind, n])
    print(len(rows), "rows summarized ->", OUT)


if __name__ == "__main__":
    main()
