"""Shared scheduling candidates and plan-independent Python reference helpers."""

from datetime import datetime, timedelta
from itertools import combinations

from typedflow.catalog.registry import load_fixtures

FX = load_fixtures("scheduling")
S = {"type": "string"}
I = {"type": "integer"}
INTERVAL = {"type": "object", "required": ["start", "end"], "properties": {"start": S, "end": S}}
SLOTS = {"type": "object", "required": ["slots", "count"],
         "properties": {"slots": {"type": "array", "items": INTERVAL}, "count": I}}
MEETING = {"type": "object", "required": ["meeting_id", "attendees", "start", "duration_min", "room"],
           "properties": {"meeting_id": S, "attendees": {"type": "array", "items": S},
                          "start": S, "duration_min": I, "room": S}}
MEETINGS = {"type": "object", "required": ["meetings"],
            "properties": {"meetings": {"type": "array", "items": MEETING}}}
CALENDAR_TOOLS = ["get_calendar", "combine_calendars", "intersect_free_slots", "get_calendar_summary"]
BOOK_TOOLS = CALENDAR_TOOLS + ["get_room_availability", "book_meeting", "list_meetings"]


def calendar_cases():
    """Distinct fixture-only cases; no held-out solver results are used to tune them."""
    return [{"person_a": a, "person_b": b, "attendees": [a, b], "date": day,
             "duration_min": duration, "work_start": day + "T13:00+00:00", "work_end": day + "T16:00+00:00"}
            for a, b in combinations(sorted(FX["people"]), 2) for day in FX["dates"] for duration in (30, 45)]


def reference_slots(params, catalog):
    """Compute expected slots directly in Python, independently of the workflow/intersection tool."""
    calendars = [catalog.call("get_calendar", person=params[key], date=params["date"])
                 for key in ("person_a", "person_b")]
    busy = [(datetime.fromisoformat(i["start"]), datetime.fromisoformat(i["end"]))
            for calendar in calendars for i in calendar["busy"]]
    start, end = (datetime.fromisoformat(params[k]) for k in ("work_start", "work_end"))
    duration = timedelta(minutes=params["duration_min"])
    result = []
    while start + duration <= end:
        if all(start + duration <= a or start >= b for a, b in busy):
            result.append({"start": start.isoformat(timespec="minutes"),
                           "end": (start + duration).isoformat(timespec="minutes")})
        start += timedelta(minutes=15)
    return {"slots": result, "count": len(result)}


def first_available(params, catalog):
    """Inspect the first two common candidates in order using direct Python control flow."""
    for index, slot in enumerate(reference_slots(params, catalog)["slots"][:2]):
        available = catalog.call("get_room_availability", date=params["date"], start=slot["start"],
                                 duration_min=params["duration_min"])
        if available["rooms"]:
            return index, available
    raise ValueError("Fixtures must provide a room within the first two candidates")


def reference_booking(params, catalog, preferred=False):
    """Choose and book directly; no TFSM/DAG or test interpreter is consulted."""
    _, available = first_available(params, catalog)
    room = available["rooms"][0]["room_id"]
    if preferred and any(r["room_id"] == params["preferred_room"] for r in available["rooms"]):
        room = params["preferred_room"]
    catalog.call("book_meeting", attendees=params["attendees"], start=available["start"],
                 duration_min=params["duration_min"], room=room)
    result = catalog.call("list_meetings", person=params["person_a"], date=params["date"])
    return result, result["meetings"]
