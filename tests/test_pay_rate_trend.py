"""What an hour of care cost in pay, month by month.

The rate is the pay run's own money over the minutes it paid for, so a month with no pay has
no rate at all rather than a perfect one.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_rate_trend
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_pay_line(database: Database, *, period_start: date, minutes: int, amount_cents: int) -> None:
    """One live pay line for a period."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{period_start.isoformat()}",
            carer_id=CARER_ID,
            period_start=period_start,
            period_end=period_start.replace(day=28),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_rate_is_pay_over_minutes(database: Database, seeded: None) -> None:
    a_pay_line(database, period_start=date(2026, 3, 2), minutes=600, amount_cents=15_000)

    trend = pay_rate_trend.pay_rate_trend(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = trend.months[0]
    assert (month.lines, month.minutes, month.amount_cents) == (1, 600, 15_000)
    assert month.rate_cents == 1_500
    assert trend.rate_cents == 1_500


def test_a_month_with_no_pay_has_no_rate(database: Database, seeded: None) -> None:
    trend = pay_rate_trend.pay_rate_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.rate_cents for month in trend.months] == [0, 0, 0]
    assert trend.rate_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_rate_trend.pay_rate_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-rate-trend", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {"month": "2026-03", "lines": 0, "minutes": 0, "amount_cents": 0, "rate_cents": 0}
    ]


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-rate-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No months in the window." not in out
    assert "2026-03" in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-rate-trend", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,lines,minutes,amount_cents,rate_cents"
