"""Helpers for UTC timestamp formatting/parsing used by route history.

All timestamps are stored in UTC as fixed-width ISO 8601 strings
(``YYYY-MM-DDTHH:MM:SS.ffffff+00:00``) so that plain lexicographic string
comparison in SQL (``created_at >= ?`` / ``created_at <= ?``) agrees with
chronological ordering.
"""
from __future__ import annotations

from datetime import datetime, timezone

TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S.%f+00:00"


def utc_now_iso() -> str:
    """Current UTC time formatted for storage in ``route_history.created_at``."""
    return datetime.now(timezone.utc).strftime(TIMESTAMP_FORMAT)


def parse_history_boundary(value: str, *, end_of_day: bool) -> str:
    """Parse a user-supplied ``date_from``/``date_to`` filter value.

    Accepted formats:
      * ``YYYY-MM-DD`` (a calendar date; expanded to 00:00:00.000000 for
        ``date_from`` or 23:59:59.999999 for ``date_to``, both UTC)
      * Full ISO 8601 datetime, e.g. ``2026-01-31T13:45:00`` or
        ``2026-01-31T13:45:00Z`` or with an explicit UTC offset such as
        ``+05:30``. Naive datetimes (no offset) are assumed to already be UTC.

    Returns the value re-formatted to match ``TIMESTAMP_FORMAT`` so it can be
    compared directly against stored ``created_at`` values.

    Raises ``ValueError`` if the value cannot be parsed.
    """
    raw = value.strip()
    if not raw:
        raise ValueError("date value must not be empty")

    if len(raw) == 10:
        dt = datetime.strptime(raw, "%Y-%m-%d")
        if end_of_day:
            dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        iso_value = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        dt = datetime.fromisoformat(iso_value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)

    return dt.strftime(TIMESTAMP_FORMAT)
