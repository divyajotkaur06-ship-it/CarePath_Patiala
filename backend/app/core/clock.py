"""Single source of "now" so business rules (past slots, same-day check-in) are testable."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import get_settings

_override: datetime | None = None


def now_utc() -> datetime:
    if _override is not None:
        return _override
    return datetime.now(timezone.utc)


def set_now(value: datetime | None) -> None:
    """Freeze the clock (tests only). Pass None to restore real time."""
    global _override
    if value is not None and value.tzinfo is None:
        raise ValueError("frozen time must be timezone-aware")
    _override = value.astimezone(timezone.utc) if value else None


def local_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().app_timezone)


def to_local(value: datetime) -> datetime:
    return value.astimezone(local_tz())


def local_today() -> date:
    return to_local(now_utc()).date()


def local_day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    """UTC [start, end) covering one calendar day in the application timezone."""
    tz = local_tz()
    start = datetime.combine(day, time.min, tzinfo=tz)
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)
