"""How much of the wage bill one carer carries.

The figure is read from the live pay lines of the window, so it is what was actually paid for
the periods inside it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_concentration
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_pay_line(database: Database, *, amount_cents: int, minutes: int) -> None:
    """One live pay line for the seeded carer."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id="pay_1",
            carer_id=CARER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 7),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_share_is_of_the_whole_wage_bill(database: Database, seeded: None) -> None:
    a_pay_line(database, amount_cents=15_000, minutes=600)

    report = pay_concentration.pay_concentration(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.carers[0]
    assert (row.carer_reference, row.amount_cents, row.minutes) == ("CAR-001", 15_000, 600)
    assert report.share_bp(row) == 10_000
    assert report.amount_cents == 15_000


def test_no_pay_reads_as_no_rows(database: Database, seeded: None) -> None:
    report = pay_concentration.pay_concentration(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.carers == ()
    assert report.amount_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_concentration.pay_concentration(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "pay-concentration", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-concentration", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["carer,name,runs,minutes,amount_cents,share_bp"]
