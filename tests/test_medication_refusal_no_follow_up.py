"""Refused doses that were never recorded as given again."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_refusal_no_follow_up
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


def a_dose(database: Database, *, event_id: str, due_on: date, outcome: MedOutcome) -> None:
    """One recorded dose on a day."""
    medication_store.insert_event(
        database,
        MedicationEvent(
            id=event_id,
            medication_id="med_1",
            client_id=CLIENT_ID,
            visit_id=None,
            due_on=due_on,
            outcome=outcome,
            note="said no to it" if outcome == MedOutcome.REFUSED else "",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_a_refusal_with_nothing_after_it_is_listed(database: Database, seeded: None) -> None:
    a_medicine(database)
    a_dose(database, event_id="evt_r", due_on=date(2026, 1, 8), outcome=MedOutcome.REFUSED)

    report = medication_refusal_no_follow_up.medication_refusal_no_follow_up(database, **WINDOW)

    assert [row.event_id for row in report.rows] == ["evt_r"]
    assert report.rows[0].note == "said no to it"


def test_a_refusal_followed_by_a_given_dose_is_left_out(database: Database, seeded: None) -> None:
    a_medicine(database)
    a_dose(database, event_id="evt_r", due_on=date(2026, 1, 8), outcome=MedOutcome.REFUSED)
    a_dose(database, event_id="evt_g", due_on=date(2026, 1, 9), outcome=MedOutcome.GIVEN)

    assert (
        medication_refusal_no_follow_up.medication_refusal_no_follow_up(database, **WINDOW).rows
        == ()
    )


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_refusal_no_follow_up.medication_refusal_no_follow_up(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "medication-refusal-no-follow-up",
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
        "medication-refusal-no-follow-up",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "event_id,client_reference,medicine,due_on,note"
