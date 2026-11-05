"""Easy: look up a timezone and convert a fixture timestamp (two calls)."""

from typedflow.tasks.templates.scheduling_common import FX, S

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "local_time", "scheduling", "easy", False
OBJECTIVE = "Convert {time} from {from_tz} to {person}'s local timezone. Return time and timezone."
ALLOWED = ["get_timezone", "convert_timezone", "get_calendar_summary"]
DROP_FOR_INFEASIBLE = None
OUTPUT_SCHEMA = {"type": "object", "required": ["time", "timezone"], "properties": {"time": S, "timezone": S}}
COMPARE = {"time": "exact", "timezone": "exact"}


def candidates():
    return [{"person": person, "time": date + "T13:00+00:00", "from_tz": "UTC"}
            for person in sorted(FX["people"]) for date in FX["dates"]]


def stratum(params, catalog):
    return FX["people"][params["person"]]["timezone"]


def solve(params, catalog):
    from datetime import datetime
    from typedflow.catalog.domains.scheduling.timeutils import zone
    timezone = catalog.call("get_timezone", person=params["person"])["timezone"]
    value = datetime.fromisoformat(params["time"]).astimezone(zone(timezone)).isoformat(timespec="minutes")
    return {"time": value, "timezone": timezone}, []
