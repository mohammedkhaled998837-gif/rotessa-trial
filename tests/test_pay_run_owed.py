"""Which pay periods nobody has paid.

A period is read from its own end date to the day the report is run, and only once it has ended.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_run_owed
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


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


def test_each_unpaid_period_is_counted_with_its_wait(database: Database, seeded: None) -> None:
    a_pay_line(database, suffix="a", period_start=date(2026, 1, 1), period_end=date(2026, 1, 7))
    a_pay_line(
        database,
        suffix="b",
        period_start=date(2026, 1, 8),
        period_end=date(2026, 1, 14),
        amount_cents=9_000,
    )
    a_pay_line(
        database,
        suffix="c",
        period_start=date(2026, 1, 15),
        period_end=date(2026, 1, 21),
        paid_on=date(2026, 1, 24),
    )

    report = pay_run_owed.pay_run_owed(database, as_of=date(2026, 2, 1))

    assert report.periods == 2
    assert report.owed_cents == 21_000
    assert report.rows[0].period_end == date(2026, 1, 7)
    assert report.rows[0].waiting_days == 25
    assert report.rows[0].carers == 1


def test_a_period_still_running_is_not_counted(database: Database, seeded: None) -> None:
    a_pay_line(database, suffix="d", period_start=date(2026, 2, 1), period_end=date(2026, 2, 28))

    report = pay_run_owed.pay_run_owed(database, as_of=date(2026, 2, 10))

    assert report.rows == ()
    assert report.longest_wait == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-run-owed", "--as-of", "2026-02-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "pay-run-owed", "--as-of", "2026-02-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("period_start,period_end,carers,minutes,owed_cents,waiting_days")
