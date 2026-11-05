"""Scheduling acceptance and idempotent recovery in actual pinned Sherpa."""

from dataclasses import replace
import json
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires the pinned Sherpa optional dependency")
with patch("nltk.download", return_value=False):
    from typedflow.runtime.agent import run_workflow

from typedflow.catalog import load_domains
from typedflow.catalog.registry import Catalog
from typedflow.repair.controller import RepairController
from typedflow.runtime.faults import FaultConfig
from typedflow.tasks.scheduling_builder import manual_for_task

TASKS = [json.loads(line) for split in ("dev", "test")
         for line in Path(f"data/tasks/scheduling/{split}.jsonl").read_text().splitlines()]
C = load_domains(("common", "scheduling"))


@pytest.mark.parametrize("task", TASKS, ids=lambda task: task["task_id"])
def test_all_scheduling_cases_run_in_real_sherpa(task):
    result = run_workflow(manual_for_task(task), task["inputs"], catalog=C, task=task)
    assert not result.runtime_failure, result.to_dict()
    if task["feasible"]:
        assert result.terminal == "success" and result.final_output == task["expected"]["value"]
        assert list(result.final_store["meetings"].values()) == task["expected_side_effects"]
        if task["difficulty"] == "easy":
            assert 2 <= result.tool_calls <= 3
        elif task["difficulty"] == "medium":
            assert 4 <= result.tool_calls <= 6
        else:
            assert result.tool_calls >= 7
    else:
        assert result.terminal == "abstained" and result.final_output is None and result.tool_calls == 0
        assert not result.final_store["meetings"]
    assert not result.final_store["tickets"]


def test_sampled_booking_branches_are_both_exercised():
    reached = set()
    for task in TASKS:
        if task["requires_branch"] and task["feasible"]:
            result = run_workflow(manual_for_task(task), task["inputs"], catalog=C, task=task)
            reached |= {event["transition_id"] for event in result.trace}
    assert {"use_first", "use_second", "book_preferred", "book_fallback"} <= reached


def test_malformed_booking_retry_has_exactly_one_meeting(monkeypatch):
    task = next(t for t in TASKS if t["template"] == "book_earliest" and t["split"] == "dev")
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "malformed_output" if tool == "book_meeting" and k == 1 else None)
    result = run_workflow(manual_for_task(task), task["inputs"], catalog=C, task=task,
                          fault_config=FaultConfig(task_id=task["task_id"], rate=0.25),
                          recovery_controller=RepairController(mode="fixed"))
    assert result.terminal == "success", result.to_dict()
    assert result.final_output == task["expected"]["value"]
    assert len(result.final_store["meetings"]) == 1
    assert list(result.final_store["meetings"].values()) == task["expected_side_effects"]
    assert result.failures[0].store_changed and result.cost["repair_calls"] == 0
    assert [c["tool"] for c in result.tool_call_records].count("book_meeting") == 2


def test_wrapped_unaudited_booking_is_not_implicitly_trusted(monkeypatch):
    task = next(t for t in TASKS if t["template"] == "book_earliest" and t["split"] == "dev")
    original = C.get("book_meeting")
    invoked = []
    def wrapped(**kwargs):
        invoked.append(kwargs)
        return original.fn(**kwargs)
    catalog = Catalog(dict(C.registry, book_meeting=replace(original, fn=wrapped)))
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "malformed_output" if tool == "book_meeting" and k == 1 else None)
    result = run_workflow(manual_for_task(task), task["inputs"], catalog=catalog, task=task,
                          fault_config=FaultConfig(task_id=task["task_id"], rate=0.25),
                          recovery_controller=RepairController(mode="fixed"))
    assert result.terminal == "abstained" and result.end_reason == "unsafe_replay"
    assert len(invoked) == len(result.final_store["meetings"]) == 1


@pytest.mark.parametrize("case", ["empty_slots", "no_second_slot", "no_rooms"])
def test_guarded_abstention_never_indexes_missing_slots_or_writes(case):
    from copy import deepcopy
    task = deepcopy(next(t for t in TASKS if t["template"] == "book_earliest" and t["split"] == "dev"))
    registry = dict(C.registry)
    if case == "empty_slots":
        original = C.get("get_calendar")
        def busy(**kwargs):
            calendar = original.fn(**kwargs)
            calendar["busy"] = [{"start": task["inputs"]["work_start"], "end": task["inputs"]["work_end"]}]
            return calendar
        registry["get_calendar"] = replace(original, fn=busy)
    elif case == "no_second_slot":
        task["inputs"].update(date="2026-11-02", duration_min=30, work_start="2026-11-02T13:00+00:00",
                               work_end="2026-11-02T13:30+00:00")
    else:
        original = C.get("get_room_availability")
        registry["get_room_availability"] = replace(original, fn=lambda **kwargs: {"start": kwargs["start"], "rooms": [], "count": 0})
    result = run_workflow(manual_for_task(task), task["inputs"], catalog=Catalog(registry), task=task)
    assert result.terminal == "abstained" and not result.runtime_failure
    assert result.final_output is None and not result.final_store["meetings"]
    assert not any(call["tool"] == "book_meeting" for call in result.tool_call_records)
