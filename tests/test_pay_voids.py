"""What was taken back off pay runs, month by month.

A withdrawn line is read against the month it was withdrawn in.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_voids
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_voided_line(
    database: Database, *, suffix: str, minutes: int, amount_cents: int, at: str
) -> None:
    """One pay line withdrawn at an instant."""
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
    pay_line_store.void_pay_lines(
        database,
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 7),
        voided_by="desk",
        reason="wrong period",
        at=at,
    )


def test_a_withdrawn_line_is_counted_in_its_month(database: Database, seeded: None) -> None:
    a_voided_line(
        database, suffix="a", minutes=600, amount_cents=15_000, at="2026-01-09T10:00:00+00:00"
    )

    report = pay_voids.pay_voids(database, **WINDOW)

    january = report.months[0]
    assert january.lines == 1
    assert january.minutes == 600
    assert january.hours == 10.0
    assert january.reasons == (("wrong period", 1),)
    assert report.amount_cents == 15_000


def test_a_month_with_nothing_withdrawn_counts_as_zero(database: Database, seeded: None) -> None:
    report = pay_voids.pay_voids(database, **WINDOW)

    assert report.months[0].lines == 0
    assert report.lines == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_voids.pay_voids(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-voids", "--from", "2026-01-01", "--to", "2026-01-31")

    assert [row["month"] for row in rows] == ["2026-01"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-voids", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,reason,lines,minutes,amount_cents"
