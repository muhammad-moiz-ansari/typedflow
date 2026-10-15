from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from typedflow.executor import WorkflowExecutor
from typedflow.metrics import summarize_results
from typedflow.model import Workflow
from typedflow.tools import default_registry


def load_workflows() -> list[Workflow]:
    raw = json.loads((ROOT / "data" / "evaluation_cases.json").read_text(encoding="utf-8"))
    return [Workflow.from_dict(case) for case in raw]


def run(enable_repair: bool):
    executor = WorkflowExecutor(default_registry(), enable_repair=enable_repair)
    return [executor.execute(workflow) for workflow in load_workflows()]


def main() -> None:
    static_results = run(enable_repair=False)
    repair_results = run(enable_repair=True)
    payload = {
        "static": {
            "metrics": summarize_results(static_results),
            "cases": [asdict(result) for result in static_results],
        },
        "validated_repair": {
            "metrics": summarize_results(repair_results),
            "cases": [asdict(result) for result in repair_results],
        },
    }
    output = ROOT / "results" / "baseline_results.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("TypedFlow Phase 1 baseline")
    print("configuration       validity   execution   recovered   calls   latency_ms")
    for name, block in payload.items():
        metrics = block["metrics"]
        print(
            f"{name:18} {metrics['validity_rate']:.2f}       "
            f"{metrics['execution_success_rate']:.2f}        "
            f"{metrics['recovered_failures']:>3}       "
            f"{metrics['mean_tool_calls']:.2f}    {metrics['mean_latency_ms']:.3f}"
        )
    print(f"\nWrote {output}")


if __name__ == "__main__":
    main()
