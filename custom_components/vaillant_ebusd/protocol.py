"""Parsing and formatting of ebusd's MQTT payloads (pure Python)."""

from __future__ import annotations

from datetime import date, datetime
import json
import re
from typing import Any

from .catalog import WINDOW_COUNT

NO_TIME = "-:-"
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]0$|^24:00$")
_SENSOR_FAULTS = ("circuit", "cutoff")

type Windows = list[list[str]]


def parse_payload(payload: str) -> dict[str, Any] | None:
    """Return the fields of a JSON payload, None when it is not one.

    An empty payload means that the device has no value ("empty").
    """
    if not payload.strip():
        return {}
    try:
        data = json.loads(payload)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    fields = {
        key: item.get("value") if isinstance(item, dict) else item
        for key, item in data.items()
    }
    if fields.get("sensor") in _SENSOR_FAULTS:
        return dict.fromkeys(fields)
    return fields


def field_value(fields: dict[str, Any], field: str) -> Any:
    """Return a field; a message with one field may name it differently.

    The state of a sensor ("sensor") does not count as a field of its own.
    """
    if field in fields:
        return fields[field]
    names = [name for name in fields if name != "sensor"]
    return fields[names[0]] if field == "value" and len(names) == 1 else None


def parse_date(value: Any) -> date | None:
    """Parse ebusd's DD.MM.YYYY."""
    try:
        return datetime.strptime(str(value), "%d.%m.%Y").date()
    except ValueError:
        return None


def format_date(value: date) -> str:
    """Format a date the way ebusd expects it."""
    return value.strftime("%d.%m.%Y")


def parse_windows(fields: dict[str, Any]) -> Windows:
    """Return the from/to pairs of one day of a weekly program."""
    values = list(fields.values())
    return [
        [start, end]
        for start, end in zip(values[::2], values[1::2], strict=False)
        if start and end and NO_TIME not in (start, end) and start != end
    ]


def format_windows(windows: Windows) -> str:
    """Validate the windows of one day and format them for ebusd."""
    if len(windows) > WINDOW_COUNT:
        raise ValueError("too_many_windows")
    previous = "00:00"
    for start, end in windows:
        if not _TIME.match(start) or not _TIME.match(end):
            raise ValueError("invalid_time")
        if start < previous or end <= start:
            raise ValueError("windows_overlap")
        previous = end
    padded = windows + [[NO_TIME, NO_TIME]] * (WINDOW_COUNT - len(windows))
    return ";".join(time for window in padded for time in window)
