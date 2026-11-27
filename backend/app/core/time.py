from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def app_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().app_timezone)


def now_utc() -> datetime:
    return datetime.now(UTC)


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def to_local(value: datetime | None) -> datetime | None:
    value = ensure_utc(value)
    return value.astimezone(app_tz()) if value else None


def format_local(value: datetime | None) -> str | None:
    local = to_local(value)
    return local.isoformat(timespec="seconds") if local else None


def local_today() -> date:
    current = to_local(now_utc())
    assert current is not None
    return current.date()


def local_day_start_utc(day: date) -> datetime:
    local = datetime.combine(day, time.min, tzinfo=app_tz())
    return local.astimezone(UTC)


def local_day_end_utc(day: date) -> datetime:
    return local_day_start_utc(day + timedelta(days=1))


def local_week_bounds_utc(today: date | None = None) -> tuple[datetime, datetime]:
    today = today or local_today()
    monday = today - timedelta(days=today.weekday())
    return local_day_start_utc(monday), local_day_start_utc(monday + timedelta(days=7))
