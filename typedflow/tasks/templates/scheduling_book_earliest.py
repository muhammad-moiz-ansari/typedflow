"""Hard + branch: book the first of two candidates with any room (7+ calls)."""

from typedflow.tasks.templates.scheduling_common import BOOK_TOOLS, MEETINGS, calendar_cases, first_available, reference_booking

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "book_earliest", "scheduling", "hard", True
OBJECTIVE = ("For {attendees} on {date}, find common {duration_min}-minute candidates on the 15-minute "
             "grid in {work_start} to {work_end}. Check the first two in order and book the first with "
             "a room; choose the smallest room ID. Return {person_a}'s bookings created in this run.")
ALLOWED, DROP_FOR_INFEASIBLE = BOOK_TOOLS, "book_meeting"
OUTPUT_SCHEMA, COMPARE = MEETINGS, {"meetings": "ordered"}


def candidates():
    return calendar_cases()


def stratum(params, catalog):
    return "first" if first_available(params, catalog)[0] == 0 else "second"


def solve(params, catalog):
    return reference_booking(params, catalog)
