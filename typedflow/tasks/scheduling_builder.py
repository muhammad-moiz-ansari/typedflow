"""Build scheduling tasks via the shared builder's build_all discovery interface."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from typedflow.catalog import load_domains, store
from typedflow.tasks.templates import (scheduling_local_time, scheduling_common_slots,
                                       scheduling_available_rooms, scheduling_book_earliest,
                                       scheduling_book_preferred_room)
from typedflow.tasks.templates._base import build_task, pick_instances

TEMPLATES = [scheduling_local_time, scheduling_common_slots, scheduling_available_rooms,
             scheduling_book_earliest, scheduling_book_preferred_room]
INFEASIBLE = {("book_earliest", 5), ("book_preferred_room", 5)}


def build_all() -> list[dict]:
    """Build 25 deterministic cases in isolated solver state, preserving caller state."""
    catalog = load_domains(("common", "scheduling"))
    original = deepcopy(store.STORE)
    try:
        store.reset()
        tasks = []
        for template in TEMPLATES:
            for index, params in enumerate(pick_instances(template, catalog), 1):
                tasks.append(build_task(template, params, index, catalog, (template.NAME, index) in INFEASIBLE))
        return tasks
    finally:
        store.STORE.clear()
        store.STORE.update(original)


def manual_for_task(task: dict) -> dict:
    """Choose manual execution/abstention from capabilities, never expected answers."""
    spec = json.loads((Path(__file__).parents[1] / "baselines/manual" / f"scheduling_{task['template']}.json").read_text())
    required = {t["action"]["tool"] for t in spec["transitions"] if "action" in t}
    if required <= set(task["allowed_tools"]):
        return spec
    return {"spec_version": "tfsm/1", "name": "scheduling_missing_capability",
            "inputs": spec["inputs"], "initial": "start",
            "states": [{"name": "start"}, {"name": "abstain", "terminal": "abstained"}],
            "transitions": [{"id": "abstain", "trigger": "missing_capability", "source": "start", "dest": "abstain"}],
            "output": {"ref": "unused"}, "limits": {"max_steps": 1, "max_visits_per_state": 1}}


def main(argv=None) -> None:
    """Write scheduling JSONL without touching any other domain or old evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("data/tasks/scheduling"))
    args = parser.parse_args(argv)
    tasks = build_all()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for split in ("dev", "test"):
        rows = [task for task in tasks if task["split"] == split]
        (args.out_dir / f"{split}.jsonl").write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")
        print(f"{split}: {len(rows)}")


if __name__ == "__main__":
    main()
