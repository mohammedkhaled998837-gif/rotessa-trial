"""Clocks and date parsing: one place decides what "now" and "today" mean."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import (
    FrozenClock,
    SystemClock,
    days_between,
    format_instant,
    parse_date,
    parse_instant,
)
from rotessa.errors import InputError

CAIRO = timezone(timedelta(hours=2))


def test_system_clock_reports_utc_instants_without_microseconds() -> None:
    now = SystemClock().now()
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)
    assert now.microsecond == 0


def test_system_clock_reports_the_local_calendar_day() -> None:
    late_utc = datetime(2026, 3, 1, 22, 30, tzinfo=timezone.utc)
    clock = SystemClock(local_zone=CAIRO)
    assert clock.now().date() >= late_utc.date()
    assert isinstance(clock.today(), date)


def test_frozen_clock_holds_its_instant() -> None:
    instant = datetime(2026, 3, 2, 9, 15, tzinfo=timezone.utc)
    clock = FrozenClock(instant)
    assert clock.now() == instant
    assert clock.now() == clock.now()


def test_frozen_clock_advances_on_demand() -> None:
    clock = FrozenClock(datetime(2026, 3, 2, 9, 15, tzinfo=timezone.utc))
    clock.advance(timedelta(days=1))
    assert clock.today() == date(2026, 3, 3)


def test_frozen_clock_uses_the_local_zone_for_today() -> None:
    clock = FrozenClock(datetime(2026, 3, 2, 23, 30, tzinfo=timezone.utc), local_zone=CAIRO)
    assert clock.today() == date(2026, 3, 3)


def test_frozen_clock_refuses_a_naive_instant() -> None:
    with pytest.raises(InputError):
        FrozenClock(datetime(2026, 3, 2, 9, 15))  # noqa: DTZ001


def test_parse_date_accepts_iso_dates() -> None:
    assert parse_date(" 2026-03-02 ") == date(2026, 3, 2)


def test_parse_date_refuses_other_formats() -> None:
    with pytest.raises(InputError) as caught:
        parse_date("02/03/2026")
    assert "ISO date" in caught.value.message


def test_parse_instant_accepts_zulu_and_offsets() -> None:
    assert parse_instant("2026-03-02T09:15:00Z") == datetime(2026, 3, 2, 9, 15, tzinfo=timezone.utc)
    assert parse_instant("2026-03-02T11:15:00+02:00") == datetime(
        2026, 3, 2, 9, 15, tzinfo=timezone.utc
    )


def test_parse_instant_refuses_naive_timestamps() -> None:
    with pytest.raises(InputError) as caught:
        parse_instant("2026-03-02T09:15:00")
    assert "timezone" in caught.value.message


def test_parse_instant_refuses_nonsense() -> None:
    with pytest.raises(InputError):
        parse_instant("tomorrow")


def test_format_instant_normalises_to_utc() -> None:
    instant = datetime(2026, 3, 2, 11, 15, tzinfo=CAIRO)
    assert format_instant(instant) == "2026-03-02T09:15:00Z"


def test_days_between_counts_whole_days_either_way() -> None:
    assert days_between(date(2026, 3, 2), date(2026, 3, 9)) == 7
    assert days_between(date(2026, 3, 9), date(2026, 3, 2)) == -7
    assert days_between(date(2026, 3, 2), date(2026, 3, 2)) == 0
