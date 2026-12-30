"""Pay lines that do not match their minutes at the carer's rate."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_line_rate_mismatch
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_pay_line(database: Database, *, line_id: str, minutes: int, amount_cents: int) -> None:
    """One pay line for the seeded carer, whose base rate is 1500 an hour."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=line_id,
            carer_id=CARER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_line_that_is_its_minutes_at_the_rate_is_left_out(
    database: Database, seeded: None
) -> None:
    a_pay_line(database, line_id="pay_a", minutes=600, amount_cents=15_000)

    assert pay_line_rate_mismatch.pay_line_rate_mismatch(database, **WINDOW).rows == ()


def test_a_line_paid_more_than_its_rate_is_listed(database: Database, seeded: None) -> None:
    a_pay_line(database, line_id="pay_b", minutes=600, amount_cents=18_000)

    report = pay_line_rate_mismatch.pay_line_rate_mismatch(database, **WINDOW)

    assert [row.pay_line_id for row in report.rows] == ["pay_b"]
    assert report.rows[0].expected_cents == 15_000
    assert report.overpaid_cents == 3_000
    assert report.short_cents == 0


def test_a_line_paid_less_than_its_rate_is_listed(database: Database, seeded: None) -> None:
    a_pay_line(database, line_id="pay_c", minutes=600, amount_cents=12_000)

    report = pay_line_rate_mismatch.pay_line_rate_mismatch(database, **WINDOW)

    assert report.short_cents == 3_000
    assert report.overpaid_cents == 0


def test_a_voided_line_is_left_out(database: Database, seeded: None) -> None:
    a_pay_line(database, line_id="pay_d", minutes=600, amount_cents=18_000)
    pay_line_store.void_pay_lines(
        database,
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 14),
        voided_by="desk",
        reason="duplicate",
        at=CLOCK.now().isoformat(),
    )

    assert pay_line_rate_mismatch.pay_line_rate_mismatch(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "pay-line-rate-mismatch", "--from", "2026-03-01", "--to", "2026-03-31"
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
        "pay-line-rate-mismatch",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "pay_line_id,carer_reference,period_end,minutes,amount_cents,expected_cents"
    )
