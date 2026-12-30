"""Doses recorded with no visit behind them."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_event_no_visit
from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_medicine(database: Database) -> None:
    """One standing medicine for the seeded client."""
    medication_store.insert_medication(
        database,
        Medication(
            id="med_1",
            client_id=CLIENT_ID,
            name="ramipril",
            dose="5mg",
            route=MedRoute.ORAL,
            due_minute=8 * 60,
            starts_on=date(2026, 1, 1),
            ends_on=None,
            instructions="with breakfast",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_dose(database: Database, *, event_id: str, visit_id: str | None) -> None:
    """One recorded dose, tied to a visit or to nothing."""
    medication_store.insert_event(
        database,
        MedicationEvent(
            id=event_id,
            medication_id="med_1",
            client_id=CLIENT_ID,
            visit_id=visit_id,
            due_on=date(2026, 1, 8),
            outcome=MedOutcome.GIVEN,
            note="taken with breakfast",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_a_dose_with_no_visit_is_listed(database: Database, seeded: None) -> None:
    a_medicine(database)
    a_dose(database, event_id="evt_1", visit_id=None)

    report = medication_event_no_visit.medication_event_no_visit(database, **WINDOW)

    assert [row.event_id for row in report.rows] == ["evt_1"]
    assert report.rows[0].medicine == "ramipril"
    assert report.given == 1


def test_a_dose_with_a_visit_is_left_out(database: Database, seeded: None) -> None:
    from tests.factories import a_visit

    a_medicine(database)
    visit = a_visit(database, CLOCK.now(), day_on=date(2026, 1, 8))
    a_dose(database, event_id="evt_2", visit_id=visit.id)

    assert medication_event_no_visit.medication_event_no_visit(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_event_no_visit.medication_event_no_visit(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "medication-event-no-visit",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "medication-event-no-visit",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("event_id,client_reference,medicine,due_on,outcome,recorded_by")
