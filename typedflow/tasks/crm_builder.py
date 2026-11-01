"""Build CRM tasks: ``python -m typedflow.tasks.crm_builder`` writes data/tasks/crm/{dev,test}.jsonl."""
from __future__ import annotations

import json
from pathlib import Path

from typedflow.catalog.registry import load_domains
from typedflow.tasks.templates import (crm_delivered_total, crm_escalate_delayed, crm_order_count,
                                       crm_refund_eligibility, crm_top_order)
from typedflow.tasks.templates._base import build_task, pick_instances

TEMPLATES = [crm_order_count, crm_refund_eligibility, crm_delivered_total, crm_top_order,
             crm_escalate_delayed]
# 2 of the 20 test tasks are infeasible: instance 05 of these templates.
INFEASIBLE = {("refund_eligibility", 5), ("delivered_total", 5)}


def build_all() -> list[dict]:
    """All 25 CRM tasks (5 templates x 5 instances), deterministic."""
    catalog = load_domains()
    tasks = []
    for mod in TEMPLATES:
        for i, params in enumerate(pick_instances(mod, catalog), start=1):
            tasks.append(build_task(mod, params, i, catalog, (mod.NAME, i) in INFEASIBLE))
    return tasks


def main(out_dir: str = "data/tasks/crm") -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tasks = build_all()
    for split in ("dev", "test"):
        rows = [t for t in tasks if t["split"] == split]
        (out / f"{split}.jsonl").write_text("".join(json.dumps(t) + "\n" for t in rows))
        print(split, len(rows))


if __name__ == "__main__":
    main()
