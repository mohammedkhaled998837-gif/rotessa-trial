"""What the agency paid carers an hour, month by month.

The hour is the pay lines' own money over their own minutes, split by whether the money has left the
account, so an unpaid stretch does not hide behind a paid one.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_hour_trend
from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_pay_line(
    database: Database,
    *,
    suffix: str,
    period_start: date,
    minutes: int,
    amount_cents: int,
    paid_on: date | None = None,
) -> None:
    """One pay line for the seeded carer."""
    period_end = period_start + (date(2026, 1, 7) - date(2026, 1, 1))
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id=f"pay_{suffix}",
            carer_id=CARER_ID,
            period_start=period_start,
            period_end=period_end,
            visits=3,
            minutes=minutes,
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


def test_the_hour_is_the_paid_lines_own_money_over_their_own_minutes(
    database: Database, seeded: None
) -> None:
    a_pay_line(
        database,
        suffix="a",
        period_start=date(2026, 1, 5),
        minutes=600,
        amount_cents=12_000,
        paid_on=date(2026, 1, 12),
    )
    a_pay_line(
        database,
        suffix="b",
        period_start=date(2026, 1, 12),
        minutes=600,
        amount_cents=9_000,
        paid_on=date(2026, 1, 19),
    )

    report = pay_hour_trend.pay_hour_trend(database, **WINDOW)

    january = report.months[0]
    assert january.rate_cents == 1_050
    assert january.minutes == 1_200
    assert january.unpaid_cents == 0


def test_an_unpaid_stretch_does_not_hide_behind_a_paid_one(
    database: Database, seeded: None
) -> None:
    a_pay_line(
        database,
        suffix="c",
        period_start=date(2026, 2, 2),
        minutes=600,
        amount_cents=12_000,
        paid_on=date(2026, 2, 9),
    )
    a_pay_line(
        database, suffix="d", period_start=date(2026, 2, 9), minutes=600, amount_cents=12_000
    )

    report = pay_hour_trend.pay_hour_trend(database, **WINDOW)

    february = report.months[1]
    assert february.paid_minutes == 600
    assert february.rate_cents == 1_200
    assert february.unpaid_minutes == 600
    assert february.unpaid_cents == 12_000
    assert report.unpaid_cents == 12_000


def test_a_month_with_nothing_paid_has_no_hour(database: Database, seeded: None) -> None:
    a_pay_line(database, suffix="e", period_start=date(2026, 1, 6), minutes=300, amount_cents=6_000)

    report = pay_hour_trend.pay_hour_trend(database, **WINDOW)

    assert report.months[0].rate_cents is None
    assert report.months[1].rate_cents is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_hour_trend.pay_hour_trend(database, start=date(2026, 3, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-hour-trend", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-hour-trend", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "month,minutes,paid_minutes,amount_cents,paid_cents,rate_cents,unpaid_cents"
    )
