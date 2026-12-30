"""Paid pay runs marked paid with nothing to match them to the bank."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_no_reference
from rotessa.store import pay_lines as pay_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_line(database: Database, *, reference: str | None) -> None:
    """One line for the seeded carer, marked paid with or without a reference."""
    pay_store.insert_pay_line(
        database,
        pay_store.pay_line_to_record(
            {
                "id": "pay_one",
                "carer_id": CARER_ID,
                "period_start": "2026-01-05",
                "period_end": "2026-01-11",
                "visits": 1,
                "minutes": 60,
                "amount_cents": 3000,
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
                "paid_on": None,
                "paid_by": None,
                "payment_reference": None,
            }
        ),
    )
    pay_store.mark_paid(
        database,
        period_start=date(2026, 1, 5),
        period_end=date(2026, 1, 11),
        paid_on=date(2026, 1, 14),
        paid_by="manager",
        reference=reference,
    )


def test_a_paid_line_with_no_reference_is_listed(database: Database, seeded: None) -> None:
    a_line(database, reference=None)

    report = pay_no_reference.pay_no_reference(database)

    assert report.lines == 1
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.rows[0].paid_on == date(2026, 1, 14)
    assert report.amount_cents == 3000


def test_a_paid_line_with_a_reference_is_left_out(database: Database, seeded: None) -> None:
    a_line(database, reference="BACS-1")

    assert pay_no_reference.pay_no_reference(database).rows == ()


def test_an_unpaid_line_is_left_out(database: Database, seeded: None) -> None:
    pay_store.insert_pay_line(
        database,
        pay_store.pay_line_to_record(
            {
                "id": "pay_two",
                "carer_id": CARER_ID,
                "period_start": "2026-01-05",
                "period_end": "2026-01-11",
                "visits": 1,
                "minutes": 60,
                "amount_cents": 3000,
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
                "paid_on": None,
                "paid_by": None,
                "payment_reference": None,
            }
        ),
    )

    assert pay_no_reference.pay_no_reference(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-no-reference")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "pay-no-reference", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,period_start,period_end,paid_on,amount_cents"
    )
