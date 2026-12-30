"""Live pay lines for one carer that pay overlapping days."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_line_period_overlap
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_pay_line(
    database: Database, *, pay_line_id: str, period_start: date, period_end: date
) -> None:
    """One live pay line for the seeded carer."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=pay_line_id,
            carer_id=CARER_ID,
            period_start=period_start,
            period_end=period_end,
            visits=6,
            minutes=360,
            amount_cents=27_000,
            created_at=CLOCK.now(),
            created_by="payroll",
        ),
    )


def test_a_week_inside_a_fortnight_is_listed(database: Database, seeded: None) -> None:
    a_pay_line(
        database, pay_line_id="pl_f", period_start=date(2026, 1, 5), period_end=date(2026, 1, 18)
    )
    a_pay_line(
        database, pay_line_id="pl_w", period_start=date(2026, 1, 12), period_end=date(2026, 1, 18)
    )

    report = pay_line_period_overlap.pay_line_period_overlap(database)

    assert report.pairs == 1
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.paid_cents == 54_000


def test_back_to_back_periods_are_not_an_overlap(database: Database, seeded: None) -> None:
    a_pay_line(
        database, pay_line_id="pl_a", period_start=date(2026, 1, 5), period_end=date(2026, 1, 11)
    )
    a_pay_line(
        database, pay_line_id="pl_b", period_start=date(2026, 1, 12), period_end=date(2026, 1, 18)
    )

    assert pay_line_period_overlap.pay_line_period_overlap(database).rows == ()


def test_a_voided_line_does_not_overlap(database: Database, seeded: None) -> None:
    a_pay_line(
        database, pay_line_id="pl_c", period_start=date(2026, 1, 5), period_end=date(2026, 1, 18)
    )
    pay_line_store.void_pay_lines(
        database,
        period_start=date(2026, 1, 5),
        period_end=date(2026, 1, 18),
        voided_by="payroll",
        reason="run made twice",
        at="2026-01-19T09:00:00+00:00",
    )
    a_pay_line(
        database, pay_line_id="pl_d", period_start=date(2026, 1, 12), period_end=date(2026, 1, 18)
    )

    assert pay_line_period_overlap.pay_line_period_overlap(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "pay-line-period-overlap"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "pay-line-period-overlap", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,first_start,first_end,second_start,second_end,paid"
    )
