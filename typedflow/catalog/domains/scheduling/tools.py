"""Typed local calendar/room tools with atomic, idempotent meeting booking."""

from copy import deepcopy
from datetime import date as Date, datetime, timedelta
import hashlib
import json
from threading import RLock

from jsonschema import Draft202012Validator, ValidationError

from typedflow.catalog import store
from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import load_fixtures, register_alternate, tool
from typedflow.catalog.domains.scheduling.timeutils import UTC, aware, localize, overlaps, stamp, zone

FX = load_fixtures("scheduling")
_LOCK = RLock()
S = {"type": "string"}
I = {"type": "integer"}
DURATION = {"type": "integer", "minimum": 15, "maximum": 240, "multipleOf": 15}


def obj(**properties):
    """Strict object contract shared by tool inputs and outputs."""
    return {"type": "object", "required": list(properties), "properties": properties, "additionalProperties": False}


def array(items, **kwargs):
    """Typed array contract."""
    return {"type": "array", "items": items, **kwargs}


INTERVAL = obj(start=S, end=S)
CALENDAR = obj(person=S, date=S, timezone=S, busy=array(INTERVAL))
ROOM = obj(room_id=S, capacity=I)
ATTENDEES = array(S, minItems=1, maxItems=8, uniqueItems=True)
MEETING = obj(meeting_id=S, attendees=ATTENDEES, start=S, duration_min=DURATION, room=S)
_TIMEZONE_IN = obj(person=S)
_CALENDAR_IN = obj(person=S, date=S)
_COMBINE_IN = obj(first=CALENDAR, second=CALENDAR)
_INTERSECT_IN = obj(calendars=array(CALENDAR, minItems=1, maxItems=8), duration_min=DURATION, work_start=S, work_end=S)
_CONVERT_IN = obj(time=S, from_tz=S, to_tz=S)
_ROOMS_IN = obj(date=S, start=S, duration_min=DURATION)
_BOOK_IN = obj(attendees=ATTENDEES, start=S, duration_min=DURATION, room=S)


def _check(schema, args):
    try:
        Draft202012Validator(schema).validate(args)
    except ValidationError as exc:
        raise ToolError(exc.message) from exc


def _person(person):
    if person not in FX["people"]:
        raise ToolError(f"Unknown person: {person}")
    return FX["people"][person]


def _date(value):
    try:
        parsed = Date.fromisoformat(value)
    except (ValueError, TypeError) as exc:
        raise ToolError("Expected an ISO calendar date") from exc
    if value != parsed.isoformat():
        raise ToolError("Expected a canonical YYYY-MM-DD date")
    if parsed.isoformat() not in FX["dates"]:
        raise ToolError("Date is outside the fixture service horizon")
    return parsed


def _busy(person):
    profile = _person(person)
    intervals = []
    for day in FX["dates"]:
        for item in profile["calendars"][day]:
            intervals.append((localize(item["start"], profile["timezone"]).astimezone(UTC),
                              localize(item["end"], profile["timezone"]).astimezone(UTC)))
    for meeting in store.STORE["meetings"].values():
        if person in meeting["attendees"]:
            start = aware(meeting["start"])
            intervals.append((start, start + timedelta(minutes=meeting["duration_min"])))
    return intervals


@tool("get_timezone", "scheduling", _TIMEZONE_IN, obj(timezone=S),
      alternates=["lookup_timezone_backup"], drift=("timezone", "iana_timezone"))
def get_timezone(person):
    """Find the person's IANA timezone."""
    _check(_TIMEZONE_IN, locals())
    return {"timezone": _person(person)["timezone"]}


@tool("get_calendar", "scheduling", _CALENDAR_IN, CALENDAR,
      alternates=["get_calendar_backup"], drift=("busy", "events"))
def get_calendar(person, date):
    """Busy intervals for the person's local date, including this run's bookings."""
    _check(_CALENDAR_IN, locals())
    day, profile = _date(date), _person(person)
    start = localize(f"{day}T00:00", profile["timezone"]).astimezone(UTC)
    end = localize(f"{day + timedelta(days=1)}T00:00", profile["timezone"]).astimezone(UTC)
    busy = [{"start": stamp(max(a, start)), "end": stamp(min(b, end))}
            for a, b in _busy(person) if overlaps(a, b, start, end)]
    return {"person": person, "date": date, "timezone": profile["timezone"],
            "busy": sorted(busy, key=lambda item: (item["start"], item["end"]))}


@tool("combine_calendars", "scheduling", _COMBINE_IN, obj(calendars=array(CALENDAR)),
      drift=("calendars", "schedules"))
def combine_calendars(first, second):
    """Combine two typed calendars so TFSM refs can feed the intersection tool."""
    _check(_COMBINE_IN, locals())
    return {"calendars": deepcopy([first, second])}


@tool("intersect_free_slots", "scheduling", _INTERSECT_IN, obj(slots=array(INTERVAL), count=I),
      drift=("slots", "candidates"))
def intersect_free_slots(calendars, duration_min, work_start, work_end):
    """Common candidate slots on a 15-minute grid anchored at work_start."""
    _check(_INTERSECT_IN, locals())
    start, end = aware(work_start), aware(work_end)
    if end <= start or end - start > timedelta(days=1):
        raise ToolError("Work window must be positive and no longer than 24 hours")
    busy = []
    for calendar in calendars:
        _date(calendar["date"])
        day = Date.fromisoformat(calendar["date"])
        day_start = localize(f"{day}T00:00", calendar["timezone"]).astimezone(UTC)
        day_end = localize(f"{day + timedelta(days=1)}T00:00", calendar["timezone"]).astimezone(UTC)
        if start < day_start or end > day_end:
            raise ToolError("Work window exceeds a provided calendar's local-date coverage")
        for item in calendar["busy"]:
            a, b = aware(item["start"]), aware(item["end"])
            if b <= a:
                raise ToolError("Busy intervals must have positive duration")
            busy.append((a, b))
    slots = []
    candidate = start
    duration = timedelta(minutes=duration_min)
    while candidate + duration <= end:
        if not any(overlaps(candidate, candidate + duration, a, b) for a, b in busy):
            slots.append({"start": stamp(candidate), "end": stamp(candidate + duration)})
        candidate += timedelta(minutes=15)
    return {"slots": slots, "count": len(slots)}


@tool("convert_timezone", "scheduling", _CONVERT_IN, obj(time=S, timezone=S),
      drift=("time", "converted_time"))
def convert_timezone(time, from_tz, to_tz):
    """Convert a minute-precision local/offset time, rejecting DST ambiguity."""
    _check(_CONVERT_IN, locals())
    return {"time": stamp(localize(time, from_tz).astimezone(zone(to_tz))), "timezone": to_tz}


@tool("get_room_availability", "scheduling", _ROOMS_IN, obj(start=S, rooms=array(ROOM), count=I),
      alternates=["room_availability_backup"], drift=("rooms", "available_rooms"))
def get_room_availability(date, start, duration_min):
    """Rooms free for a half-open interval on a UTC service date, sorted by ID."""
    _check(_ROOMS_IN, locals())
    day, instant = _date(date), aware(start)
    end = instant + timedelta(minutes=duration_min)
    if instant.date() != day or end > datetime.combine(day + timedelta(days=1), datetime.min.time(), UTC):
        raise ToolError("Room query must lie inside the UTC service date")
    rooms = []
    for room_id, info in sorted(FX["rooms"].items()):
        busy = [(aware(item["start"]), aware(item["end"])) for item in info["busy"][date]]
        busy.extend((aware(m["start"]), aware(m["start"]) + timedelta(minutes=m["duration_min"]))
                    for m in store.STORE["meetings"].values() if m["room"] == room_id)
        if not any(overlaps(instant, end, a, b) for a, b in busy):
            rooms.append({"room_id": room_id, "capacity": info["capacity"]})
    return {"start": stamp(instant), "rooms": rooms, "count": len(rooms)}


@tool("book_meeting", "scheduling", _BOOK_IN, MEETING, side_effect=True,
      drift=("meeting_id", "booking_id"))
def book_meeting(attendees, start, duration_min, room):
    """Atomically book an available room and attendees; identical bookings are idempotent."""
    _check(_BOOK_IN, locals())
    people, instant = sorted(attendees), aware(start)
    for person in people:
        _person(person)
    if room not in FX["rooms"]:
        raise ToolError("Unknown room")
    normal_start = stamp(instant)
    identity = json.dumps([people, normal_start, duration_min, room], separators=(",", ":"))
    meeting_id = "MT-" + hashlib.sha256(identity.encode()).hexdigest()[:16].upper()
    with _LOCK:
        existing = store.STORE["meetings"].get(meeting_id)
        if existing is not None:
            return deepcopy(existing)
        if instant < aware(FX["fixed_now"]):
            raise ToolError("Cannot book before fixture now")
        available = get_room_availability(instant.date().isoformat(), normal_start, duration_min)["rooms"]
        if not any(r["room_id"] == room and r["capacity"] >= len(people) for r in available):
            raise ToolError("Room conflict or insufficient capacity")
        end = instant + timedelta(minutes=duration_min)
        if any(overlaps(instant, end, a, b) for person in people for a, b in _busy(person)):
            raise ToolError("Attendee calendar conflict")
        meeting = {"meeting_id": meeting_id, "attendees": people, "start": normal_start,
                   "duration_min": duration_min, "room": room}
        store.STORE["meetings"][meeting_id] = deepcopy(meeting)
        return deepcopy(meeting)


@tool("list_meetings", "scheduling", _CALENDAR_IN, obj(meetings=array(MEETING)),
      drift=("meetings", "bookings"))
def list_meetings(person, date):
    """This run's bookings for a person on a UTC service date, sorted by start/ID."""
    _check(_CALENDAR_IN, locals())
    _person(person)
    _date(date)
    meetings = [deepcopy(m) for m in store.STORE["meetings"].values()
                if person in m["attendees"] and aware(m["start"]).date().isoformat() == date]
    return {"meetings": sorted(meetings, key=lambda m: (m["start"], m["meeting_id"]))}


@tool("get_calendar_summary", "scheduling", _CALENDAR_IN, S)
def get_calendar_summary(person, date):
    """DECOY: a human-readable string, not a structured calendar."""
    _check(_CALENDAR_IN, locals())
    calendar = get_calendar(person, date)
    return f"{person} on {date}: {len(calendar['busy'])} busy intervals"


register_alternate("get_timezone", "lookup_timezone_backup")
register_alternate("get_calendar", "get_calendar_backup")
register_alternate("get_room_availability", "room_availability_backup")
