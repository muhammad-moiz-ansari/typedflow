"""Medium: local-time conversion, room lookup and count (four calls)."""

from datetime import datetime
from typedflow.catalog.domains.scheduling.timeutils import zone
from typedflow.tasks.templates.scheduling_common import FX, I

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "available_rooms", "scheduling", "medium", False
OBJECTIVE = ("How many rooms are free for a {duration_min}-minute meeting at {time} in {person}'s "
             "local timezone? Query the UTC service date {date} and return count.")
ALLOWED = ["get_timezone", "convert_timezone", "get_room_availability", "count_items", "get_calendar_summary"]
DROP_FOR_INFEASIBLE = None
OUTPUT_SCHEMA = {"type": "object", "required": ["count"], "properties": {"count": I}}
COMPARE = {"count": "exact"}


def candidates():
    return [{"person": person, "date": day, "duration_min": duration,
             "time": datetime.fromisoformat(day + "T13:00+00:00").astimezone(zone(profile["timezone"])).replace(tzinfo=None).isoformat(timespec="minutes")}
            for person, profile in sorted(FX["people"].items()) for day in FX["dates"] for duration in (30, 45)]


def stratum(params, catalog):
    return params["date"]


def solve(params, catalog):
    timezone = catalog.call("get_timezone", person=params["person"])["timezone"]
    start = datetime.fromisoformat(params["time"]).replace(tzinfo=zone(timezone)).astimezone(zone("UTC")).isoformat(timespec="minutes")
    rooms = catalog.call("get_room_availability", date=params["date"], start=start, duration_min=params["duration_min"])["rooms"]
    return {"count": len(rooms)}, []
