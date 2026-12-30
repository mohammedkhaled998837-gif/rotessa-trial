"""How long a carer waited to be paid, month by month.

The wait runs from the end of the period the money was for to the day it left the account.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_lag_trend
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_pay_line(
    database: Database,
    *,
    suffix: str,
    period_start: date,
    period_end: date,
    amount_cents: int = 12_000,
    paid_on: date | None = None,
) -> None:
    """One pay line for the seeded carer, paid or not."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{suffix}",
            carer_id=CARER_ID,
            period_start=period_start,
            period_end=period_end,
            visits=3,
            minutes=600,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )
    if paid_on is not None:
        pay_line_store.mark_paid(
            database,
            period_start=period_start,
            period_end=period_end,
            paid_on=paid_on,
            paid_by="desk",
            reference=f"BACS-{suffix}",
        )


def test_the_wait_runs_from_the_end_of_the_period_to_the_day_it_was_paid(
    database: Database, seeded: None
) -> None:
    a_pay_line(
        database,
        suffix="a",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 7),
        paid_on=date(2026, 1, 10),
    )
    a_pay_line(
        database,
        suffix="b",
        period_start=date(2026, 1, 8),
        period_end=date(2026, 1, 14),
        paid_on=date(2026, 1, 24),
    )

    report = pay_lag_trend.pay_lag_trend(database, **WINDOW)

    january = report.months[0]
    assert january.paid == 2
    assert january.average_wait == 6.5
    assert january.longest_wait == 10


def test_a_period_with_no_payment_is_counted_as_owed_not_as_waiting(
    database: Database, seeded: None
) -> None:
    a_pay_line(
        database,
        suffix="c",
        period_start=date(2026, 2, 1),
        period_end=date(2026, 2, 7),
        paid_on=date(2026, 2, 9),
    )
    a_pay_line(
        database,
        suffix="d",
        period_start=date(2026, 2, 8),
        period_end=date(2026, 2, 14),
        amount_cents=9_000,
    )

    report = pay_lag_trend.pay_lag_trend(database, **WINDOW)

    february = report.months[1]
    assert february.paid == 1
    assert february.unpaid == 1
    assert february.unpaid_cents == 9_000
    assert report.unpaid_cents == 9_000


def test_a_month_with_nothing_paid_has_no_average(database: Database, seeded: None) -> None:
    a_pay_line(database, suffix="e", period_start=date(2026, 1, 1), period_end=date(2026, 1, 7))

    report = pay_lag_trend.pay_lag_trend(database, **WINDOW)

    assert report.months[0].average_wait is None
    assert report.longest_wait == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_lag_trend.pay_lag_trend(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-lag-trend", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-lag-trend", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "month,lines,paid,average_wait_days,longest_wait_days,unpaid,unpaid_cents"
    )
