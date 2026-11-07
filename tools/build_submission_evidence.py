"""Read-only evidence extraction. No inference, oracle selection or score repair."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission" / "evidence"


def rows(relative: str) -> list[dict]:
    return [json.loads(s) for s in (ROOT / relative).read_text(encoding="utf-8").splitlines() if s.strip()]


def write_csv(name: str, records: list[dict]) -> None:
    with (OUT / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sources = [
        "results/base_dev_20261107/comparison/runs.jsonl",
        "results/track_a_reduced_20261107/summary.json",
        "results/track_a_reduced_20261107/qwen3-runs/runs.jsonl",
        "results/track_a_reduced_20261107/qwen35-runs/runs.jsonl",
        "results/devbatch_20261106/g1-qwen35-verified-replay/runs.jsonl",
        "results/devbatch_20261106/g1-qwen3-8192-verified-replay/runs.jsonl",
    ]
    heldout_path = "results/heldout420_20261107/summary.json"
    if (ROOT / heldout_path).exists():
        sources.append(heldout_path)
    inventory = [{"path": p, "sha256": hashlib.sha256((ROOT / p).read_bytes()).hexdigest()} for p in sources]
    (OUT / "sources.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    base = rows(sources[0])
    assert len(base) == 90
    groups = defaultdict(list)
    for r in base:
        groups[r["system"], r["fault_rate"]].append(r)
    baseline = []
    for (system, rate), rs in sorted(groups.items()):
        assert len(rs) == 15
        baseline.append({"system": system, "fault_rate": rate, "attempts": len(rs),
                         "correct": sum(bool(r["oracle"]["passed"]) for r in rs),
                         "invalid": sum(not r["experiment_valid"] for r in rs),
                         "tool_calls": sum(len(r["tool_calls"]) for r in rs),
                         "independent_repetitions": 1, "split": "dev"})
    write_csv("baseline.csv", baseline)

    generation, failures = [], []
    for model, path in [("qwen35", sources[4]), ("qwen3-8192-trial", sources[5])]:
        data = rows(path)
        assert len(data) == 105
        for system in sorted({r["system"] for r in data}):
            rs = [r for r in data if r["system"] == system]
            assert len(rs) == 15
            generation.append({"model": model, "system": system, "attempts": len(rs),
                               "correct": sum(bool(r["outcome"]["oracle_pass"]) for r in rs),
                               "provider_or_experiment_invalid": sum(not r["experiment_valid"] for r in rs),
                               "independent_repetitions": 1, "split": "dev"})
            # Multi-label issue occurrences per observation; never call this a
            # mutually exclusive human-coded failure taxonomy.
            counts = Counter()
            for r in rs:
                if r["outcome"]["oracle_pass"]:
                    continue
                codes = {e["code"] for e in (r.get("generation_validation") or {}).get("errors", [])}
                counts.update(codes)
                if not r["experiment_valid"]:
                    counts["experiment_invalid"] += 1
            for code, n in sorted(counts.items()):
                failures.append({"model": model, "system": system, "label": code, "observations": n,
                                 "denominator_attempts": len(rs), "coding": "automatic record issue, multi-label"})
    write_csv("generation.csv", generation)
    write_csv("failure_issue_counts.csv", failures)

    summary = json.loads((ROOT / sources[1]).read_text(encoding="utf-8"))
    track = []
    for model, path in [("qwen35", sources[3]), ("qwen3", sources[2])]:
        data = rows(path)
        assert len(data) == 400
        official = summary["models"][model]["official"]
        for system in ("S0", "S1"):
            rs = [r for r in data if r["system"] == system]
            assert len(rs) == 200
            condition = next((c for c in official.get("conditions", []) if c["condition"] == f"{system}-rep0"), None)
            track.append({"model": model, "system": system, "attempts": len(rs),
                          "structurally_valid": sum(bool(r["structurally_valid"]) for r in rs),
                          "provider_invalid": sum(not r["experiment_valid"] for r in rs),
                          "official_node_f1": condition["scores"]["node"]["f1_score"] if condition else None,
                          "official_graph_f1": condition["scores"]["graph"]["f1_score"] if condition else None,
                          "score_status": "complete" if condition else "blocked", "independent_repetitions": 1})
    write_csv("track_a.csv", track)
    # Cases are selected by stable input order, not by an invented explanation.
    # Mixed-system successes do not fulfill two distinct TF-success examples.
    cases = []
    for outcome in (True, False):
        selected = [r for r in base if bool(r["oracle"]["passed"]) == outcome][:2]
        for r in selected:
            cases.append({"source": sources[0], "run_id": r["run_id"], "task_id": r["task_id"],
                          "system": r["system"], "oracle_pass": outcome,
                          "review_status": "unreviewed baseline case; not a TF success claim"})
    (OUT / "case_review.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    lines = ["# Submission evidence export", "", "Generated by `python tools/build_submission_evidence.py` from committed observations.",
             "No model calls, score changes, row removal or independent repetitions are created.", "",
             "## Baselines: development only, one repetition", "", "| System | Fault rate | Correct / attempted | Invalid |",
             "| --- | ---: | ---: | ---: |"]
    lines += [f"| {r['system']} | {r['fault_rate']} | {r['correct']}/{r['attempts']} | {r['invalid']} |" for r in baseline]
    lines += ["", "## Official Track A", "", "| Model | System | Structural valid / 200 | Node F1 | Graph F1 | Invalid |",
              "| --- | --- | ---: | ---: | ---: | ---: |"]
    for r in track:
        nf = f"{r['official_node_f1']:.6f}" if r['official_node_f1'] is not None else "blocked"
        gf = f"{r['official_graph_f1']:.6f}" if r['official_graph_f1'] is not None else "blocked"
        lines.append(f"| {r['model']} | {r['system']} | {r['structurally_valid']}/200 | {nf} | {gf} | {r['provider_invalid']} |")
    lines += ["", "`generation.csv` contains all seven conditions for both 15-task dev grids.",
              "`failure_issue_counts.csv` counts automatic multi-label validation issues on unsuccessful rows;",
              "it is not a human-reviewed mutually exclusive failure taxonomy. `case_review.json` is an",
              "unreviewed baseline case queue, not evidence of two successful proposed-system tasks.",
              "`sources.json` hashes every input. Replays are source reconstructions, never new samples.",
              "No SD or significance test is produced for a single repetition. Provider-invalid grids remain",
              "blocked for formal reporting. See `../../docs/PHASE2_SUBMISSION_STATUS.md` for unmet requirements."]
    if (ROOT / heldout_path).exists():
        heldout = json.loads((ROOT / heldout_path).read_text(encoding="utf-8"))
        assert heldout["rows"] == 420 and sum(r["attempted"] for r in heldout["groups"]) == 420
        write_csv("heldout.csv", heldout["groups"])
        lines += ["", "## Completed reduced held-out study", "",
                  "420 Qwen3.5 4B observations on 15 fixed tasks, one repetition; all 420 replay exactly.",
                  "See heldout.csv and ../../results/heldout420_20261107/README.md. Forty invalid observations remain.",
                  "Full TF solves 0/15 at either rate; manual M0/M1 solve 15/15 without faults and 3/15 versus 5/15 at .25.",
                  "No successful-repair frontier or three-repeat compliance is established. Held-out R-L and DeepSeek were omitted."]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
