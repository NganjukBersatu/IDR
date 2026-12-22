"""Waktu: titik waktu selalu UTC, tanggal bisnis dihitung dengan zona usaha (ID IANA), tidak pernah dengan zona server."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


def now() -> datetime:
    return datetime.now(UTC)


def local_date(instant: datetime, time_zone: str) -> date:
    """Tanggal kalender titik waktu itu di zona usaha; titik waktu tanpa zona dianggap UTC."""
    aware = instant if instant.tzinfo is not None else instant.replace(tzinfo=UTC)
    return aware.astimezone(ZoneInfo(time_zone)).date()


def today(time_zone: str) -> date:
    return local_date(now(), time_zone)


def month_start(day: date) -> date:
    return day.replace(day=1)


def add_months(month: date, count: int) -> date:
    """Awal bulan count bulan dari awal bulan month; count negatif berarti mundur."""
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)


def months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month
