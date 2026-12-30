"""How long a carer waits to be paid for a period.

A run nobody has paid has no lag yet, so it is counted as unpaid rather than as a zero,
which would make the average look better than it is.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_lag
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_pay_line(database: Database, *, paid_on: date | None, period_end: date) -> None:
    """One live pay run for a period, paid or not."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{period_end.isoformat()}",
            carer_id=CARER_ID,
            period_start=period_end.replace(day=1),
            period_end=period_end,
            visits=4,
            minutes=600,
            amount_cents=15_000,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )
    if paid_on is not None:
        pay_line_store.mark_paid(
            database,
            period_start=period_end.replace(day=1),
            period_end=period_end,
            paid_on=paid_on,
            paid_by="manager",
            reference=None,
        )


def test_a_paid_run_counts_the_days(database: Database, seeded: None) -> None:
    a_pay_line(database, period_end=date(2026, 3, 8), paid_on=date(2026, 3, 12))

    report = pay_lag.pay_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = report.months[0]
    assert (month.runs, month.paid, month.unpaid) == (1, 1, 0)
    assert month.average_days == 4
    assert report.average_days == 4


def test_an_unpaid_run_is_not_a_zero(database: Database, seeded: None) -> None:
    a_pay_line(database, period_end=date(2026, 3, 8), paid_on=None)

    report = pay_lag.pay_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.months[0].unpaid == 1
    assert report.months[0].average_days == 0
    assert report.average_days == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_lag.pay_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [{"month": "2026-03", "runs": 0, "paid": 0, "unpaid": 0, "average_days": 0}]


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "pay-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert status == 0
    assert "0 runs unpaid" in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-lag", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,runs,paid,unpaid,average_days"
    assert out.splitlines()[1] == "2026-03,0,0,0,0"
