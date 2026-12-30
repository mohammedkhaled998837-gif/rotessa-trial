"""Rounds dated after the medicine ended."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_event_after_end
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_medicine(database: Database, *, ends_on: date | None) -> None:
    """One medicine for the seeded client, ending on whatever day it is given."""
    medication_store.insert_medication(
        database,
        Medication(
            id="med_a",
            client_id=CLIENT_ID,
            name="ramipril",
            dose="5mg",
            route=MedRoute.ORAL,
            due_minute=8 * 60,
            starts_on=date(2026, 2, 1),
            ends_on=ends_on,
            instructions="with breakfast",
            status=MedStatus.STOPPED,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_round(database: Database, *, event_id: str, due_on: date) -> None:
    """One round recorded against the medicine."""
    medication_store.insert_event(
        database,
        MedicationEvent(
            id=event_id,
            medication_id="med_a",
            client_id=CLIENT_ID,
            visit_id=None,
            due_on=due_on,
            outcome=MedOutcome.GIVEN,
            note="",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_a_round_after_the_medicine_ended_is_listed(database: Database, seeded: None) -> None:
    a_medicine(database, ends_on=date(2026, 3, 5))
    a_round(database, event_id="evt_a", due_on=date(2026, 3, 12))

    report = medication_event_after_end.medication_event_after_end(database, **WINDOW)

    assert [row.event_id for row in report.rows] == ["evt_a"]
    assert report.rows[0].days_late == 7


def test_a_round_on_the_last_day_is_left_out(database: Database, seeded: None) -> None:
    a_medicine(database, ends_on=date(2026, 3, 12))
    a_round(database, event_id="evt_b", due_on=date(2026, 3, 12))

    assert medication_event_after_end.medication_event_after_end(database, **WINDOW).rows == ()


def test_a_medicine_with_no_end_day_is_left_out(database: Database, seeded: None) -> None:
    a_medicine(database, ends_on=None)
    a_round(database, event_id="evt_c", due_on=date(2026, 3, 20))

    assert medication_event_after_end.medication_event_after_end(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "medication-event-after-end",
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
        "medication-event-after-end",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("event_id,medication_id,name,client_reference,due_on,ends_on")
