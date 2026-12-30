"""Who is on the books, rolled forward from the care itself.

A roll-forward is only worth reading if the closing figure of one month is the opening
figure of the next, so the tests pin the handover, the client whose care begins on the
first of a month, the client whose care ends, and the version history that must not be
mistaken for two clients.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plans, roster_movement
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
SECOND_CLIENT_ID = "cli_second"


def care(
    database: Database,
    *,
    starts_on: date,
    ends_on: date | None = None,
    client_id: str = CLIENT_ID,
) -> None:
    """A client's care, from the day it started and, when it is over, the day it ended."""
    plans.create_plan(
        database,
        CLOCK,
        client_id=client_id,
        starts_on=starts_on,
        ends_on=ends_on,
        actor="coordinator",
    )


def test_the_closing_figure_is_the_next_opening(database: Database, seeded: None) -> None:
    care(database, starts_on=date(2026, 1, 15))

    months = roster_movement.client_movement(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [(month.opening, month.started, month.ended, month.closing) for month in months] == [
        (0, 1, 0, 1),
        (1, 0, 0, 1),
        (1, 0, 0, 1),
    ]


def test_care_that_starts_on_the_first_is_a_start_not_an_opening(
    database: Database, seeded: None
) -> None:
    care(database, starts_on=date(2026, 2, 1))

    months = roster_movement.client_movement(
        database, start=date(2026, 2, 1), end=date(2026, 2, 28)
    )

    assert months[0].opening == 0
    assert months[0].started == 1
    assert months[0].closing == 1


def test_care_that_ends_leaves_the_books(database: Database, seeded: None) -> None:
    care(database, starts_on=date(2026, 1, 5), ends_on=date(2026, 2, 20))

    months = roster_movement.client_movement(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [(month.opening, month.ended, month.closing) for month in months] == [
        (0, 0, 1),
        (1, 1, 0),
        (0, 0, 0),
    ]


def test_a_client_on_the_books_for_the_whole_window_is_never_a_movement(
    database: Database, seeded: None
) -> None:
    care(database, starts_on=date(2025, 6, 1))

    months = roster_movement.client_movement(
        database, start=date(2026, 1, 1), end=date(2026, 2, 28)
    )

    assert [(month.opening, month.started, month.ended) for month in months] == [
        (1, 0, 0),
        (1, 0, 0),
    ]


def test_an_open_version_means_the_care_has_not_ended(database: Database, seeded: None) -> None:
    care(database, starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 31))
    care(database, starts_on=date(2026, 2, 1))

    months = roster_movement.client_movement(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [(month.opening, month.started, month.ended) for month in months] == [
        (0, 1, 0),
        (1, 0, 0),
        (1, 0, 0),
    ]


def test_a_month_with_nothing_in_it_keeps_its_row(database: Database, seeded: None) -> None:
    months = roster_movement.client_movement(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [month.month_start for month in months] == [
        date(2026, 1, 1),
        date(2026, 2, 1),
        date(2026, 3, 1),
    ]
    assert all(month.closing == 0 for month in months)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        roster_movement.client_movement(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-movement", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == [{"month": "2026-03", "opening": 0, "started": 1, "ended": 0, "closing": 1}]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-movement", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,opening,started,ended,closing"
    assert out.splitlines()[1] == "2026-03,0,1,0,1"


def test_the_table_closes_on_the_last_month(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-movement", "--from", "2026-03-01", "--to", "2026-04-30"
    )

    assert status == 0
    assert "closed 1 clients" in out
