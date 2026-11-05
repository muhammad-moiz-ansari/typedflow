"""Materialize five explicitly designed, parameterized scheduling TFSMs."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

S = {"type": "string"}
I = {"type": "integer"}
CALENDAR_INPUTS = {"person_a": S, "person_b": S, "attendees": {"type": "array", "items": S},
                   "date": S, "duration_min": I, "work_start": S, "work_end": S}


def ref(path):
    return {"ref": path}


def const(value):
    return {"const": value}


class Plan:
    """Small authoring helper; every transition below is explicitly hand-designed."""

    def __init__(self, name, inputs):
        self.spec = {"spec_version": "tfsm/1", "name": name, "inputs": deepcopy(inputs), "initial": "start",
                     "states": [{"name": "start"}], "transitions": [], "output": ref("result"),
                     "limits": {"max_steps": 30, "max_visits_per_state": 3}}

    def edge(self, name, source, dest, tool=None, args=None, output=None, guard=None):
        for state in (source, dest):
            if not any(s["name"] == state for s in self.spec["states"]):
                item = {"name": state}
                if state in ("done", "abstain"):
                    item["terminal"] = "success" if state == "done" else "abstained"
                self.spec["states"].append(item)
        transition = {"id": name, "trigger": name, "source": source, "dest": dest}
        if tool:
            transition["action"] = {"tool": tool, "args": args, "output_key": output}
        if guard:
            transition["guard"] = guard
        self.spec["transitions"].append(transition)


def calendar_prefix(plan, output="slots", dest="slots_ready"):
    """Explicit four-call calendar chain, shared by read and booking plans."""
    plan.edge("calendar_a", "start", "have_a", "get_calendar",
              {"person": ref("input.person_a"), "date": ref("input.date")}, "calendar_a")
    plan.edge("calendar_b", "have_a", "have_b", "get_calendar",
              {"person": ref("input.person_b"), "date": ref("input.date")}, "calendar_b")
    plan.edge("combine", "have_b", "combined", "combine_calendars",
              {"first": ref("calendar_a"), "second": ref("calendar_b")}, "calendars")
    plan.edge("intersect", "combined", dest, "intersect_free_slots",
              {"calendars": ref("calendars.calendars"), "duration_min": ref("input.duration_min"),
               "work_start": ref("input.work_start"), "work_end": ref("input.work_end")}, output)


def room_args(index):
    return {"date": ref("input.date"), "start": ref(f"slots.slots.{index}.start"), "duration_min": ref("input.duration_min")}


def booking_prefix(plan):
    calendar_prefix(plan)
    plan.edge("first_room", "slots_ready", "first_checked", "get_room_availability", room_args(0), "availability",
              {"ref": "slots.count", "op": ">", "value": const(0)})
    plan.edge("no_slots", "slots_ready", "abstain")
    plan.edge("use_first", "first_checked", "choose_room", guard={"ref": "availability.count", "op": ">", "value": const(0)})
    plan.edge("second_room", "first_checked", "second_checked", "get_room_availability", room_args(1), "availability",
              {"ref": "slots.slots", "op": "len>", "value": const(1)})
    plan.edge("no_second", "first_checked", "abstain")
    plan.edge("use_second", "second_checked", "choose_room", guard={"ref": "availability.count", "op": ">", "value": const(0)})
    plan.edge("no_rooms", "second_checked", "abstain")


def book_args(room_ref):
    return {"attendees": ref("input.attendees"), "start": ref("availability.start"),
            "duration_min": ref("input.duration_min"), "room": ref(room_ref)}


def plans():
    """Return the five authored workflows without executing tools or solvers."""
    local = Plan("scheduling_local_time", {"person": S, "time": S, "from_tz": S})
    local.edge("timezone", "start", "have_zone", "get_timezone", {"person": ref("input.person")}, "timezone")
    local.edge("convert", "have_zone", "done", "convert_timezone",
               {"time": ref("input.time"), "from_tz": ref("input.from_tz"), "to_tz": ref("timezone.timezone")}, "result")
    common = Plan("scheduling_common_slots", CALENDAR_INPUTS)
    calendar_prefix(common, output="result", dest="done")
    rooms = Plan("scheduling_available_rooms", {"person": S, "date": S, "duration_min": I, "time": S})
    rooms.edge("timezone", "start", "have_zone", "get_timezone", {"person": ref("input.person")}, "timezone")
    rooms.edge("convert", "have_zone", "utc", "convert_timezone",
               {"time": ref("input.time"), "from_tz": ref("timezone.timezone"), "to_tz": const("UTC")}, "instant")
    rooms.edge("rooms", "utc", "have_rooms", "get_room_availability",
               {"date": ref("input.date"), "start": ref("instant.time"), "duration_min": ref("input.duration_min")}, "availability")
    rooms.edge("count", "have_rooms", "done", "count_items", {"items": ref("availability.rooms")}, "result")
    first = Plan("scheduling_book_earliest", CALENDAR_INPUTS)
    booking_prefix(first)
    first.edge("book", "choose_room", "booked", "book_meeting", book_args("availability.rooms.0.room_id"), "booking")
    preferred = Plan("scheduling_book_preferred_room", dict(CALENDAR_INPUTS, preferred_room=S))
    booking_prefix(preferred)
    preferred.edge("preferred", "choose_room", "preferred_filtered", "filter_items",
                   {"items": ref("availability.rooms"), "field": const("room_id"), "op": const("=="),
                    "value": ref("input.preferred_room")}, "preferred")
    preferred.edge("preferred_ids", "preferred_filtered", "preference_checked", "pluck",
                   {"items": ref("preferred.items"), "field": const("room_id")}, "preferred_ids")
    preferred.edge("book_preferred", "preference_checked", "booked", "book_meeting", book_args("preferred_ids.values.0"), "booking",
                   {"ref": "preferred_ids.values", "op": "len>", "value": const(0)})
    preferred.edge("book_fallback", "preference_checked", "booked", "book_meeting", book_args("availability.rooms.0.room_id"), "booking")
    for plan in (first, preferred):
        plan.edge("list", "booked", "done", "list_meetings", {"person": ref("input.person_a"), "date": ref("input.date")}, "result")
    return {plan.spec["name"]: plan.spec for plan in (local, common, rooms, first, preferred)}


def main(argv=None):
    """Write scheduling JSON only; existing CRM/product artifacts are untouched."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).parent)
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, spec in plans().items():
        (args.out_dir / f"{name}.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
