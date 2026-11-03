"""Seeded, domain-stratified failure selection for human labelling."""
from __future__ import annotations

from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random

TAXONOMY = ("wrong_tool", "type_mismatch", "missing_step", "bad_guard",
            "repair_wrong_fix", "repair_over_budget", "should_have_abstained",
            "false_abstain", "drift_misdiagnosed")
SYSTEMS = ("TF", "E0", "B0", "R-L")


def sample_failures(rows: list[dict], *, count: int = 10, seed: int = 4015) -> list[dict]:
    """Round-robin domains within each system; never duplicate sparse failures."""
    if count < 0 or len({r["run_id"] for r in rows}) != len(rows):
        raise ValueError("count must be nonnegative and run ids unique")
    chosen = []
    for system in SYSTEMS:
        groups = defaultdict(list)
        for row in sorted(rows, key=lambda r: r["run_id"]):
            if row["system"] == system and not row["outcome"]["oracle_pass"]:
                groups[row["domain"]].append(row)
        rng = random.Random(f"{seed}:{system}")
        for domain in sorted(groups):
            rng.shuffle(groups[domain])
        selected = []
        while len(selected) < count and any(groups.values()):
            for domain in sorted(groups):
                if groups[domain] and len(selected) < count:
                    selected.append(groups[domain].pop())
        chosen.extend(selected)
    return chosen


def _diagram(spec: dict) -> str:
    states = spec.get("states", [])
    ids = {s["name"]: f"s{i}" for i, s in enumerate(states)}
    lines = ["stateDiagram-v2"]
    for name, identifier in ids.items():
        safe = name.replace('"', "'").replace("\n", " ")
        lines.append(f'    state "{safe}" as {identifier}')
    if spec.get("initial") in ids:
        lines.append(f"    [*] --> {ids[spec['initial']]}")
    for transition in spec.get("transitions", []):
        if transition.get("source") in ids and transition.get("dest") in ids:
            lines.append(f"    {ids[transition['source']]} --> {ids[transition['dest']]}")
    return "\n".join(lines)


def export_failures(rows: list[dict], tasks: dict[str, dict], directory: Path) -> list[str]:
    """Write review bundles exclusively; existing human labels are never replaced."""
    selected = sample_failures(rows)
    if directory.exists() and any(directory.iterdir()):
        raise FileExistsError("choose an empty output directory to preserve review labels")
    for row in selected:
        if row["task_id"] not in tasks:
            raise ValueError(f"missing task: {row['task_id']}")
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "failure_labels.csv").open("x", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["run_id", "task_id", "system", "domain", "label", "notes", "review_file"])
        for row in selected:
            filename = hashlib.sha256(row["run_id"].encode()).hexdigest() + ".md"
            task = tasks[row["task_id"]]
            parts = [f"# Failed run: {row['run_id']}", task["objective"],
                     "Human label required. Taxonomy: " + ", ".join(TAXONOMY)]
            for version in row["spec_versions"]:
                spec = version["spec"]
                if spec.get("spec_version") == "tfsm/1":
                    parts.append("```mermaid\n" + _diagram(spec) + "\n```")
                parts.append("```json\n" + json.dumps(version, indent=2) + "\n```")
            parts.append("## Trace and outcome\n```json\n" + json.dumps(
                {k: row[k] for k in ("trace", "faults_realised", "outcome")}, indent=2) + "\n```")
            (directory / filename).write_text("\n\n".join(parts), encoding="utf-8")
            writer.writerow([row["run_id"], row["task_id"], row["system"], row["domain"], "", "", filename])
    return [r["run_id"] for r in selected]
