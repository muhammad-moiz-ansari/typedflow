"""Hard + two branches: candidate fallback and preferred room selection (9+ calls)."""

from typedflow.tasks.templates.scheduling_common import BOOK_TOOLS, FX, MEETINGS, calendar_cases, first_available, reference_booking

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "book_preferred_room", "scheduling", "hard", True
OBJECTIVE = ("For {attendees} on {date}, find common {duration_min}-minute candidates on the 15-minute grid "
             "in {work_start} to {work_end}. Use the first of the first two candidates with any room. "
             "Prefer {preferred_room} if available there; otherwise choose the smallest room ID. "
             "Book once and return {person_a}'s bookings created in this run.")
ALLOWED, DROP_FOR_INFEASIBLE = BOOK_TOOLS + ["filter_items", "pluck"], "book_meeting"
OUTPUT_SCHEMA, COMPARE = MEETINGS, {"meetings": "ordered"}


def candidates():
    return [dict(case, preferred_room=room) for case in calendar_cases() for room in sorted(FX["rooms"])]


def stratum(params, catalog):
    _, available = first_available(params, catalog)
    return "preferred" if any(r["room_id"] == params["preferred_room"] for r in available["rooms"]) else "fallback"


def solve(params, catalog):
    return reference_booking(params, catalog, preferred=True)
