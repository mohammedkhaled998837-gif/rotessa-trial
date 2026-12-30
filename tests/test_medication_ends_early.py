"""Medicines that stop before they start."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_ends_early
from rotessa.specs.enums import MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_medicine(
    database: Database, *, medication_id: str, starts_on: date, ends_on: date | None
) -> None:
    """One medicine with whatever course it was given."""
    medication_store.insert_medication(
        database,
        Medication(
            id=medication_id,
            client_id=CLIENT_ID,
            name="amoxicillin",
            dose="500mg",
            route=MedRoute.ORAL,
            due_minute=8 * 60,
            starts_on=starts_on,
            ends_on=ends_on,
            instructions="with food",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_course_that_stops_before_it_starts_is_listed(database: Database, seeded: None) -> None:
    a_medicine(
        database,
        medication_id="med_1",
        starts_on=date(2026, 1, 10),
        ends_on=date(2026, 1, 7),
    )

    report = medication_ends_early.medication_ends_early(database)

    assert [row.medication_id for row in report.rows] == ["med_1"]
    assert report.rows[0].days_backwards == 3


def test_a_normal_course_is_left_out(database: Database, seeded: None) -> None:
    a_medicine(
        database,
        medication_id="med_2",
        starts_on=date(2026, 1, 7),
        ends_on=date(2026, 1, 14),
    )

    assert medication_ends_early.medication_ends_early(database).rows == ()


def test_an_open_course_is_not_read(database: Database, seeded: None) -> None:
    a_medicine(database, medication_id="med_3", starts_on=date(2026, 1, 7), ends_on=None)

    assert medication_ends_early.medication_ends_early(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "medication-ends-early"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "medication-ends-early", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "medication_id,client_reference,name,starts_on,ends_on,days_backwards"
    )
