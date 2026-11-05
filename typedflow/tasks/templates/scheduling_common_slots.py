"""Medium: combine two calendars and find common candidates (four calls)."""

from typedflow.tasks.templates.scheduling_common import CALENDAR_TOOLS, SLOTS, calendar_cases, reference_slots

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "common_slots", "scheduling", "medium", False
OBJECTIVE = ("Find all common {duration_min}-minute candidates for {person_a} and {person_b} on {date}, "
             "on the 15-minute grid from {work_start} through {work_end}. Return slots and count.")
ALLOWED, DROP_FOR_INFEASIBLE = CALENDAR_TOOLS, None
OUTPUT_SCHEMA, COMPARE = SLOTS, {"slots": "ordered", "count": "exact"}


def candidates():
    return calendar_cases()


def stratum(params, catalog):
    return str(params["duration_min"])


def solve(params, catalog):
    return reference_slots(params, catalog), []
