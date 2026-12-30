"""Pay lines voided and still paid."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_line_paid_after_void
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_pay_line(database: Database, *, line_id: str, paid: bool) -> None:
    """One pay line for the seeded carer, paid on whatever day it is given."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=line_id,
            carer_id=CARER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            visits=4,
            minutes=600,
            amount_cents=15_000,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )
    if paid:
        pay_line_store.mark_paid(
            database,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            paid_on=date(2026, 3, 15),
            paid_by="desk",
            reference="BACS-77",
        )


def void_every_line(database: Database) -> None:
    """Withdraw every live line in the seeded period."""
    pay_line_store.void_pay_lines(
        database,
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 14),
        voided_by="desk",
        reason="duplicate run",
        at=CLOCK.now().isoformat(),
    )


def test_a_voided_line_that_records_a_payment_is_listed(database: Database, seeded: None) -> None:
    a_pay_line(database, line_id="pay_a", paid=True)
    void_every_line(database)

    report = pay_line_paid_after_void.pay_line_paid_after_void(database, **WINDOW)

    assert [row.pay_line_id for row in report.rows] == ["pay_a"]
    assert report.amount_cents == 15_000
    assert report.rows[0].void_reason == "duplicate run"


def test_a_voided_line_with_no_payment_is_left_out(database: Database, seeded: None) -> None:
    a_pay_line(database, line_id="pay_b", paid=False)
    void_every_line(database)

    assert pay_line_paid_after_void.pay_line_paid_after_void(database, **WINDOW).rows == ()


def test_a_live_line_that_was_paid_is_left_out(database: Database, seeded: None) -> None:
    a_pay_line(database, line_id="pay_c", paid=True)

    assert pay_line_paid_after_void.pay_line_paid_after_void(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "pay-line-paid-after-void",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "pay-line-paid-after-void",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "pay_line_id,carer_reference,period_start,period_end,amount_cents,paid_on"
    )
