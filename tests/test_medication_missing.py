"""Which clients had doses due that nobody recorded.

A dose is expected for every day a prescription covers, and recorded when an event exists that day.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_missing
from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 4)}


def a_medication(
    database: Database, *, starts_on: date = date(2025, 1, 1), ends_on: date | None = None
) -> None:
    """One prescription for the seeded client."""
    medication_store.insert_medication(
        database,
        Medication(
            id="med_1",
            client_id=CLIENT_ID,
            name="ramipril",
            dose="5mg",
            route=MedRoute.ORAL,
            due_minute=480,
            starts_on=starts_on,
            ends_on=ends_on,
            instructions="with breakfast",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def an_event(database: Database, *, suffix: str, on: date) -> None:
    """One recorded dose for the seeded client."""
    medication_store.insert_event(
        database,
        MedicationEvent(
            id=f"mev_{suffix}",
            medication_id="med_1",
            client_id=CLIENT_ID,
            visit_id=None,
            due_on=on,
            outcome=MedOutcome.GIVEN,
            note="",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_the_doses_due_are_counted_against_what_was_recorded(
    database: Database, seeded: None
) -> None:
    a_medication(database)
    an_event(database, suffix="a", on=date(2026, 1, 1))
    an_event(database, suffix="b", on=date(2026, 1, 2))

    report = medication_missing.medication_missing(database, **WINDOW)

    assert report.clients == 1
    assert report.rows[0].expected == 4
    assert report.rows[0].recorded == 2
    assert report.missing == 2
    assert report.rows[0].share == 0.5


def test_a_client_with_every_dose_recorded_is_not_listed(database: Database, seeded: None) -> None:
    a_medication(database)
    for index, day in enumerate(
        [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 4)]
    ):
        an_event(database, suffix=f"c{index}", on=day)

    report = medication_missing.medication_missing(database, **WINDOW)

    assert report.rows == ()
    assert report.missing == 0


def test_a_prescription_outside_the_window_is_not_counted(database: Database, seeded: None) -> None:
    a_medication(database, starts_on=date(2026, 2, 1), ends_on=None)

    report = medication_missing.medication_missing(database, **WINDOW)

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_missing.medication_missing(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "medication-missing", "--from", "2026-01-01", "--to", "2026-01-04"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "medication-missing",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-04",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,expected,recorded,missing,share"
