"""Pay lines that pay money for no visits."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_line_no_visits
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_pay_line(database: Database, *, pay_line_id: str, visits: int, amount_cents: int) -> None:
    """One pay line for a fortnight, with whatever it pays for."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=pay_line_id,
            carer_id=CARER_ID,
            period_start=date(2026, 1, 5),
            period_end=date(2026, 1, 18),
            visits=visits,
            minutes=visits * 60,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="payroll",
        ),
    )


def test_a_line_paying_for_no_visits_is_listed(database: Database, seeded: None) -> None:
    a_pay_line(database, pay_line_id="pl_1", visits=0, amount_cents=4_500)

    report = pay_line_no_visits.pay_line_no_visits(database, **WINDOW)

    assert [row.pay_line_id for row in report.rows] == ["pl_1"]
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.amount_cents == 4_500


def test_a_line_paying_for_visits_is_left_out(database: Database, seeded: None) -> None:
    a_pay_line(database, pay_line_id="pl_2", visits=6, amount_cents=27_000)

    assert pay_line_no_visits.pay_line_no_visits(database, **WINDOW).rows == ()


def test_a_line_with_no_visits_and_no_money_is_left_out(database: Database, seeded: None) -> None:
    a_pay_line(database, pay_line_id="pl_3", visits=0, amount_cents=0)

    assert pay_line_no_visits.pay_line_no_visits(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_line_no_visits.pay_line_no_visits(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "pay-line-no-visits", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "pay-line-no-visits",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("pay_line_id,carer_reference,period_start,period_end,amount")
