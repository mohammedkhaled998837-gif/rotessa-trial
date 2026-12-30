"""Which pay lines paid a carer less than their own rate.

A line is short when its money is less than its own minutes at the carer's recorded pay rate.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_under_rate
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_pay_line(database: Database, *, suffix: str, minutes: int, amount_cents: int) -> None:
    """One pay line for the seeded carer, whose rate is 1,500 an hour."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{suffix}",
            carer_id=CARER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 7),
            visits=3,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_line_below_the_rate_is_counted_with_its_gap(database: Database, seeded: None) -> None:
    a_pay_line(database, suffix="a", minutes=600, amount_cents=12_000)

    report = pay_under_rate.pay_under_rate(database, **WINDOW)

    assert report.lines == 1
    assert report.rows[0].expected_cents == 15_000
    assert report.rows[0].short_cents == 3_000
    assert report.short_cents == 3_000


def test_a_line_at_the_rate_is_not_counted(database: Database, seeded: None) -> None:
    a_pay_line(database, suffix="b", minutes=600, amount_cents=15_000)

    report = pay_under_rate.pay_under_rate(database, **WINDOW)

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_under_rate.pay_under_rate(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-under-rate", "--from", "2026-01-01", "--to", "2026-01-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-under-rate", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,period_start,period_end,minutes,paid_cents,expected_cents,short_cents"
    )
