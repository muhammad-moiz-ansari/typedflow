"""Reproducible real-runtime drift demo using scripted model responses, offline."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from typedflow.generator.llm_protocol import LLMResult
from typedflow.interactive import console_approval, execute
from typedflow.inspection import print_record
from typedflow.runtime.faults import FaultConfig, scheduled_fault

ROOT = Path(__file__).resolve().parents[1]


class DemoLLM:
    """Explicit scripted stub, never a provider/model-quality claim."""

    def __init__(self, spec):
        self.spec = deepcopy(spec)

    def complete(self, messages, purpose, rep=0):
        if purpose == "generate":
            answer = self.spec
        elif purpose == "repair":
            transition = next(t for t in self.spec["transitions"] if t.get("action", {}).get("tool") == "count_items")
            answer = {"decision": "patch", "reason": "Read the live renamed order-list field",
                      "patch": [{"op": "replace_arg", "transition_id": transition["id"],
                                 "arg": "items", "value": {"ref": "orders.order_list"}}]}
        else:
            raise ValueError("Unexpected demo request: " + purpose)
        return LLMResult(json.dumps(answer), 20, 10, 0.0)


def scenario():
    """Pick a documented hash schedule: no faults except persistent order drift."""
    task = json.loads((ROOT / "data/tasks/crm/dev.jsonl").read_text().splitlines()[0])
    spec = json.loads((ROOT / f"typedflow/baselines/manual/crm_{task['template']}.json").read_text())
    for rep in range(10000):
        config = FaultConfig(task_id=task["task_id"], rate=.25, rep=rep)
        if (scheduled_fault(config, "get_customer", 1) is None
                and scheduled_fault(config, "list_orders", 1) == "schema_drift"
                and scheduled_fault(config, "count_items", 1) is None):
            return task, spec, config
    raise ValueError("No suitable demo hash schedule found")


def run_demo(out_dir, decision="both"):
    """Use fresh outputs and record explicit scripted approvals/rejections."""
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise ValueError("Demo output already exists; choose a fresh directory")
    task, spec, config = scenario()
    out_dir.mkdir(parents=True)
    safe = {key: deepcopy(task[key]) for key in ("objective", "inputs", "allowed_tools", "output_schema", "task_id")}
    (out_dir / "task.json").write_text(json.dumps(safe, indent=2) + "\n", encoding="utf-8")
    choices = ("approved", "rejected") if decision == "both" else (decision,)
    manifest = {"evidence_kind": "scripted_stub_drift_demo", "fault_config": config.to_dict(),
                "synthetic_usage": True, "live_inference": False, "outputs": {}}
    for choice in choices:
        callback = console_approval if choice == "prompt" else lambda payload, approved=choice == "approved": approved
        row = execute(task, llm=DemoLLM(spec), supervised=True, approval_callback=callback, fault_config=config,
                      rep=config.rep, profile={"model": "scripted_demo_stub", "digest": "not-a-live-model"})
        row.update(evidence_kind="scripted_stub_drift_demo", approval_source="console" if choice == "prompt" else "scripted",
                   synthetic_usage=True, fault_selection="first repetition whose hash draws order drift and no other first-call faults")
        if choice == "approved":
            assert row["outcome"]["terminal"] == "success" and row["outcome"]["final_output"] == task["expected"]["value"]
            assert len(row["spec_versions"]) == 2
        elif choice == "rejected":
            assert row["outcome"]["terminal"] == "abstained" and len(row["spec_versions"]) == 1
            assert row["outcome"]["final_output"] is None
        row["reference_check"] = {"passed": row["outcome"]["final_output"] == task["expected"]["value"],
                                  "note": "Demo-only independent fixture comparison; not the shared experiment oracle"}
        (out_dir / f"{choice}.json").write_text(json.dumps(row, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        manifest["outputs"][choice] = {"run_id": row["run_id"], "outcome": row["outcome"]}
        print_record(row)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    manifest["base_git_sha"] = head.stdout.strip() if head.returncode == 0 else None
    from typedflow.experiments.assemble import tree_hash
    manifest["source_sha256"] = tree_hash(ROOT / "typedflow")
    import sherpa_ai
    manifest["sherpa_source_sha256"] = tree_hash(Path(sherpa_ai.__file__).resolve().parent)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--decision", choices=("both", "approved", "rejected", "prompt"), default="both")
    args = parser.parse_args(argv)
    try:
        run_demo(args.out_dir, args.decision)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
