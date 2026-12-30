"""What a pay run paid for against the care behind it.

The delivered side is the care completed for that carer inside the run's own period, priced the way
the run was built, so a gap is a lead rather than an accusation.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_variance
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_pay_line(database: Database, *, minutes: int, amount_cents: int) -> None:
    """One live pay line for the month."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id="pay_1",
            carer_id=CARER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_run_is_read_against_the_care_behind_it(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=300)
    a_pay_line(database, minutes=420, amount_cents=10_500)

    report = pay_variance.pay_variance(database, **WINDOW)

    row = report.rows[0]
    assert row.paid_minutes == 420
    assert row.delivered_minutes == 300
    assert row.gap_minutes == 120
    assert row.delivered_cents == 7_500
    assert row.gap_cents == 3_000


def test_a_run_that_matches_is_not_in_the_list(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=300)
    a_pay_line(database, minutes=300, amount_cents=7_500)

    assert pay_variance.pay_variance(database, **WINDOW).rows == ()


def test_a_run_that_paid_less_than_the_care_is_not_a_gap(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=300)
    a_pay_line(database, minutes=120, amount_cents=3_000)

    assert pay_variance.pay_variance(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_variance.pay_variance(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-variance", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-variance", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,period_start,period_end,paid_minutes,delivered_minutes,"
        "gap_minutes,amount_cents,delivered_cents,gap_cents"
    )
