"""Weeks of rota that were never sent to the carers."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import rota_unpublished
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import publications as publication_store
from rotessa.store.database import Database
from rotessa.store.records import RotaPublication
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def a_publication(database: Database, *, week_start: date) -> None:
    """One week handed to the carers."""
    publication_store.insert(
        database,
        RotaPublication(
            id="pub_one",
            week_start=week_start,
            note="",
            published_at=CLOCK.now(),
            published_by="manager",
        ),
    )


def test_a_week_with_visits_and_no_publication_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)

    report = rota_unpublished.rota_unpublished(database, as_of=MONDAY, weeks=1)

    assert report.weeks == 1
    assert report.rows[0].week_start == MONDAY
    assert report.rows[0].visits == 1
    assert report.rows[0].unassigned == 0


def test_a_published_week_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    a_publication(database, week_start=MONDAY)

    assert rota_unpublished.rota_unpublished(database, as_of=MONDAY, weeks=1).rows == ()


def test_a_week_with_nothing_booked_is_left_out(database: Database, seeded: None) -> None:
    assert rota_unpublished.rota_unpublished(database, as_of=MONDAY, weeks=2).rows == ()


def test_a_horizon_of_nothing_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        rota_unpublished.rota_unpublished(database, as_of=MONDAY, weeks=0)


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "rota-unpublished", "--as-of", "2026-03-16", "--weeks", "2")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "rota-unpublished", "--as-of", "2026-03-16", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "week_start,week_end,visits,unassigned"
