"""Minute-precision scheduling with pinned package timezone rules, never host time."""

from datetime import datetime, timezone
from functools import lru_cache
from importlib.resources import files
import re
from zoneinfo import ZoneInfo

from typedflow.catalog.errors import ToolError

UTC = timezone.utc


@lru_cache(maxsize=128)
def zone(name: str) -> ZoneInfo:
    """Load IANA rules from the pinned tzdata wheel on every operating system."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_+\-]+(?:/[A-Za-z0-9_+\-]+)*", name):
        raise ToolError("Invalid IANA timezone")
    try:
        with files("tzdata.zoneinfo").joinpath(*name.split("/")).open("rb") as stream:
            return ZoneInfo.from_file(stream, key=name)
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError, ValueError) as exc:
        raise ToolError(f"Unknown IANA timezone: {name}") from exc


def parse(value: str) -> datetime:
    """Parse ISO datetime input and reject sub-minute precision."""
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise ToolError("Expected an ISO datetime") from exc
    if result.second or result.microsecond:
        raise ToolError("Scheduling requires minute precision")
    return result


def aware(value: str) -> datetime:
    """Require an offset instead of assuming the computer's local timezone."""
    result = parse(value)
    if result.utcoffset() is None:
        raise ToolError("An explicit UTC offset is required")
    return result.astimezone(UTC)


def localize(value: str, timezone_name: str) -> datetime:
    """Reject nonexistent/ambiguous local times unless a valid offset disambiguates."""
    result, tz = parse(value), zone(timezone_name)
    if result.utcoffset() is not None:
        if result.utcoffset() != result.astimezone(tz).utcoffset():
            raise ToolError("Input offset does not match from_tz")
        return result.astimezone(tz)
    candidates = {}
    for fold in (0, 1):
        proposed = result.replace(tzinfo=tz, fold=fold)
        instant = proposed.astimezone(UTC)
        if instant.astimezone(tz).replace(tzinfo=None) == result:
            candidates[instant] = proposed
    if not candidates:
        raise ToolError("Nonexistent local time")
    if len(candidates) != 1:
        raise ToolError("Ambiguous local time; supply an explicit offset")
    return next(iter(candidates.values()))


def stamp(value: datetime) -> str:
    """Canonical ISO timestamp retaining its explicit offset."""
    return value.isoformat(timespec="minutes")


def overlaps(start, end, other_start, other_end) -> bool:
    """Half-open intervals permit an event ending when the next begins."""
    return start < other_end and end > other_start
