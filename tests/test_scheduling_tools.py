"""Deterministic scheduling contracts, timezone boundaries and write semantics."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from importlib.metadata import version

import pytest
from jsonschema import Draft202012Validator

from typedflow.catalog import load_domains, store
from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import apply_drift
from typedflow.catalog.domains.scheduling import tools

C = load_domains(("common", "scheduling"))
DAY = "2026-11-02"
START = DAY + "T13:15+00:00"


@pytest.fixture(autouse=True)
def isolated_store():
    store.reset()
    yield
    store.reset()


def test_timezone_rules_and_conversion_are_pinned():
    assert version("tzdata") == tools.FX["tzdata_version"] == "2026.1"
    assert C.call("get_timezone", person="aya") == {"timezone": "Asia/Karachi"}
    assert C.call("convert_timezone", time=START, from_tz="UTC", to_tz="Asia/Karachi")["time"] == DAY + "T18:15+05:00"
    assert C.call("convert_timezone", time=DAY + "T18:45", from_tz="Asia/Kolkata", to_tz="UTC")["time"] == START


@pytest.mark.parametrize(("time", "error"), [("2026-03-08T02:30", "Nonexistent"),
                                               ("2026-11-01T01:30", "Ambiguous"),
                                               ("2026-11-02T13:00+00:00", "offset does not match")])
def test_dst_gaps_folds_and_wrong_offsets_are_not_guessed(time, error):
    with pytest.raises(ToolError, match=error):
        C.call("convert_timezone", time=time, from_tz="America/New_York", to_tz="UTC")


def test_explicit_dst_fold_offsets_select_distinct_instants():
    one = C.call("convert_timezone", time="2026-11-01T01:30-04:00", from_tz="America/New_York", to_tz="UTC")
    two = C.call("convert_timezone", time="2026-11-01T01:30-05:00", from_tz="America/New_York", to_tz="UTC")
    assert one["time"] == "2026-11-01T05:30+00:00" and two["time"] == "2026-11-01T06:30+00:00"


@pytest.mark.parametrize("tz", ["../UTC", "/UTC", "No/Such_Zone", "UTC/nope"])
def test_invalid_timezones_fail_explicitly(tz):
    with pytest.raises(ToolError):
        C.call("convert_timezone", time=START, from_tz="UTC", to_tz=tz)


def test_calendar_is_a_copy_and_combining_does_not_alias_inputs():
    before = deepcopy(tools.FX)
    a = C.call("get_calendar", person="aya", date=DAY)
    b = C.call("get_calendar", person="ben", date=DAY)
    assert a["busy"] == [{"start": DAY + "T14:00+00:00", "end": DAY + "T14:30+00:00"}]
    combined = C.call("combine_calendars", first=a, second=b)
    a["busy"].clear()
    assert combined["calendars"][0]["busy"] and tools.FX == before
    assert isinstance(C.call("get_calendar_summary", person="aya", date=DAY), str)


def test_intersection_is_half_open_and_matches_hand_computed_slots():
    calendar = {"person": "aya", "date": DAY, "timezone": "UTC", "busy": [
        {"start": DAY + "T13:30+00:00", "end": DAY + "T14:00+00:00"}]}
    result = C.call("intersect_free_slots", calendars=[calendar], duration_min=30,
                    work_start=DAY + "T13:00+00:00", work_end=DAY + "T14:30+00:00")
    assert result == {"slots": [{"start": DAY + "T13:00+00:00", "end": DAY + "T13:30+00:00"},
                                {"start": DAY + "T14:00+00:00", "end": DAY + "T14:30+00:00"}], "count": 2}
    with pytest.raises(ToolError, match="coverage"):
        C.call("intersect_free_slots", calendars=[calendar], duration_min=30,
               work_start=DAY + "T23:30+00:00", work_end="2026-11-03T00:30+00:00")


@pytest.mark.parametrize("call", [
    lambda: C.call("get_calendar", person="nobody", date=DAY),
    lambda: C.call("get_calendar", person="aya", date="20261102"),
    lambda: C.call("get_calendar", person="aya", date="2026-12-01"),
    lambda: C.call("get_room_availability", date=DAY, start=DAY + "T13:15", duration_min=30),
    lambda: C.call("get_room_availability", date=DAY, start=START, duration_min=True),
    lambda: C.call("get_room_availability", date=DAY, start=START, duration_min=17),
    lambda: C.call("book_meeting", attendees=["aya", "aya"], start=START, duration_min=30, room="R-A"),
])
def test_invalid_inputs_do_not_write(call):
    with pytest.raises(ToolError):
        call()
    assert store.STORE == {"tickets": {}, "meetings": {}}


def test_booking_is_canonical_idempotent_and_visible_to_calendars():
    args = dict(attendees=["ben", "aya"], start=START, duration_min=30, room="R-A")
    first = C.call("book_meeting", **args)
    second = C.call("book_meeting", **dict(args, attendees=["aya", "ben"], start=DAY + "T18:15+05:00"))
    assert first == second and len(store.STORE["meetings"]) == 1
    assert first["attendees"] == ["aya", "ben"] and first["start"] == START
    assert C.call("list_meetings", person="aya", date=DAY) == {"meetings": [first]}
    assert {"start": START, "end": DAY + "T13:45+00:00"} in C.call("get_calendar", person="aya", date=DAY)["busy"]
    assert "R-A" not in [room["room_id"] for room in C.call("get_room_availability", date=DAY, start=START, duration_min=30)["rooms"]]
    first["attendees"].clear()
    assert store.STORE["meetings"][second["meeting_id"]]["attendees"] == ["aya", "ben"]


def test_room_attendee_capacity_and_fixture_conflicts_do_not_partially_write():
    first = C.call("book_meeting", attendees=["aya", "ben"], start=START, duration_min=30, room="R-A")
    snapshot = deepcopy(store.STORE)
    for args in [dict(attendees=["cora", "dan"], start=START, duration_min=30, room="R-A"),
                 dict(attendees=["aya"], start=START, duration_min=30, room="R-B"),
                 dict(attendees=["aya"], start=DAY + "T14:00+00:00", duration_min=30, room="R-B")]:
        with pytest.raises(ToolError):
            C.call("book_meeting", **args)
        assert store.STORE == snapshot
    store.reset()
    with pytest.raises(ToolError, match="capacity"):
        C.call("book_meeting", attendees=["aya", "ben", "cora", "dan", "eli"], start=START, duration_min=30, room="R-A")
    assert not store.STORE["meetings"]


def test_adjacent_bookings_and_concurrent_identical_booking_are_safe():
    args = dict(attendees=["aya", "ben"], start=START, duration_min=15, room="R-A")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: C.call("book_meeting", **args), range(8)))
    assert all(result == results[0] for result in results) and len(store.STORE["meetings"]) == 1
    C.call("book_meeting", **dict(args, start=DAY + "T13:30+00:00"))
    assert len(store.STORE["meetings"]) == 2


def test_concurrent_conflicting_bookings_have_only_one_winner():
    from threading import Barrier
    ready = Barrier(2)
    def attempt(attendees):
        ready.wait(timeout=5)
        try:
            return C.call("book_meeting", attendees=attendees, start=START, duration_min=30, room="R-A")
        except ToolError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [["aya", "ben"], ["cora", "dan"]]))
    assert sum(result is not None for result in results) == 1 and len(store.STORE["meetings"]) == 1


def arguments():
    a = C.call("get_calendar", person="aya", date=DAY)
    b = C.call("get_calendar", person="ben", date=DAY)
    return {"get_timezone": {"person": "aya"}, "get_calendar": {"person": "aya", "date": DAY},
            "combine_calendars": {"first": a, "second": b},
            "intersect_free_slots": {"calendars": [a, b], "duration_min": 30,
                                      "work_start": DAY + "T13:00+00:00", "work_end": DAY + "T16:00+00:00"},
            "convert_timezone": {"time": START, "from_tz": "UTC", "to_tz": "Asia/Karachi"},
            "get_room_availability": {"date": DAY, "start": START, "duration_min": 30},
            "book_meeting": {"attendees": ["aya", "ben"], "start": START, "duration_min": 30, "room": "R-A"},
            "list_meetings": {"person": "aya", "date": DAY}}


@pytest.mark.parametrize("name", ["get_timezone", "get_calendar", "combine_calendars", "intersect_free_slots",
                                  "convert_timezone", "get_room_availability", "book_meeting", "list_meetings"])
def test_output_contracts_and_drift_revisions(name):
    output = C.call(name, **arguments()[name])
    spec = C.get(name)
    assert Draft202012Validator(spec.output_schema).is_valid(output)
    drifted = apply_drift(spec, output)
    assert Draft202012Validator(C.describe(name, 2)["output_schema"]).is_valid(drifted)
    assert not Draft202012Validator(spec.output_schema).is_valid(drifted)
    assert spec.drift[0] in output and spec.drift[1] not in output


def test_three_alternates_have_identical_contracts_and_outputs():
    primary = ["get_timezone", "get_calendar", "get_room_availability"]
    assert sum(len(C.get(name).alternates) for name in C.domain_tools("scheduling")) == 3
    for name in primary:
        alternate, = C.get(name).alternates
        assert C.describe(name)["input_schema"] == C.describe(alternate)["input_schema"]
        assert C.describe(name)["output_schema"] == C.describe(alternate)["output_schema"]
        assert C.call(name, **arguments()[name]) == C.call(alternate, **arguments()[name])
