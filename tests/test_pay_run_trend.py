"""How much pay the agency ran, month by month.

The month is the month a pay period starts in, which is the month the run belongs to in every other
money report.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_run_trend
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def a_pay_line(
    database: Database, *, period_start: date, minutes: int, amount_cents: int, key: str = "1"
) -> None:
    """One pay run for the seeded carer."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{key}",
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


def test_each_month_is_added_up_apart(database: Database, seeded: None) -> None:
    a_pay_line(database, period_start=date(2026, 1, 1), minutes=600, amount_cents=15_000, key="1")
    a_pay_line(database, period_start=date(2026, 3, 1), minutes=300, amount_cents=7_500, key="2")

    report = pay_run_trend.pay_run_trend(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 1, 1), date(2026, 3, 1)]
    assert [row.runs for row in report.rows] == [1, 1]
    assert report.amount_cents == 22_500
    assert report.runs == 2
    assert report.rows[0].average_cents == 15_000


def test_a_window_with_no_pay_has_no_rows(database: Database, seeded: None) -> None:
    assert pay_run_trend.pay_run_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_run_trend.pay_run_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-run-trend", "--from", "2026-01-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-run-trend", "--from", "2026-01-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,runs,carers,minutes,amount_cents,average_cents")
