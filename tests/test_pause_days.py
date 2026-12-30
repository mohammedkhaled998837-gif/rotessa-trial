"""How many days of care each month had suspended.

Days are counted inside the month they fall in, so a pause across two months is split between them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pause_days
from rotessa.errors import InputError
from rotessa.store import pauses as pause_store
from rotessa.store.database import Database
from rotessa.store.records import ClientPause
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_pause(database: Database, *, suffix: str, starts_on: date, ends_on: date) -> None:
    """One pause for the seeded client."""
    pause_store.insert(
        database,
        ClientPause(
            id=f"pause_{suffix}",
            client_id=CLIENT_ID,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="in hospital",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_pause_across_two_months_is_split_between_them(database: Database, seeded: None) -> None:
    a_pause(database, suffix="a", starts_on=date(2026, 1, 28), ends_on=date(2026, 2, 4))

    report = pause_days.pause_days(database, **WINDOW)

    assert [month.days for month in report.months] == [4, 4]
    assert report.days == 8
    assert report.months[0].clients == 1


def test_a_month_with_no_pause_counts_as_zero(database: Database, seeded: None) -> None:
    a_pause(database, suffix="b", starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 6))

    report = pause_days.pause_days(database, **WINDOW)

    assert [month.pauses for month in report.months] == [1, 0]
    assert report.months[1].average_days is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pause_days.pause_days(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pause-days", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pause-days", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,pauses,days,clients,average_days"
