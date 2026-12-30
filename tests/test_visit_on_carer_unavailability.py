"""Visits booked on a day their carer cannot work."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_on_carer_unavailability
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_unavailable_block(database: Database, *, starts_on: date, ends_on: date) -> None:
    """A stretch the carer has told the agency they cannot work."""
    database.execute(
        "INSERT INTO carer_unavailability (id, carer_id, starts_on, ends_on, reason) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            f"una_{starts_on.isoformat()}",
            CARER_ID,
            starts_on.isoformat(),
            ends_on.isoformat(),
            "hospital appointment",
        ),
    )


def test_a_visit_inside_the_block_is_listed(database: Database, seeded: None) -> None:
    an_unavailable_block(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 11))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 10), state=VisitState.ASSIGNED, minutes=60)

    report = visit_on_carer_unavailability.visit_on_carer_unavailability(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].reason == "hospital appointment"
    assert report.carers == 1


def test_a_visit_on_the_first_block_day_is_listed(database: Database, seeded: None) -> None:
    an_unavailable_block(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 11))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 9), state=VisitState.ASSIGNED, minutes=60)

    assert (
        len(visit_on_carer_unavailability.visit_on_carer_unavailability(database, **WINDOW).rows)
        == 1
    )


def test_a_visit_outside_the_block_is_left_out(database: Database, seeded: None) -> None:
    an_unavailable_block(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 11))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 12), state=VisitState.ASSIGNED, minutes=60)

    assert (
        visit_on_carer_unavailability.visit_on_carer_unavailability(database, **WINDOW).rows == ()
    )


def test_a_cancelled_visit_inside_the_block_is_left_out(database: Database, seeded: None) -> None:
    an_unavailable_block(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 11))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 10), state=VisitState.CANCELLED, minutes=60)

    assert (
        visit_on_carer_unavailability.visit_on_carer_unavailability(database, **WINDOW).rows == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-on-carer-unavailability",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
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
        "visit-on-carer-unavailability",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,visit_date,carer_reference,client_reference,starts_on,ends_on,reason"
    )
