"""What happened to the doses that were due, counted apart.

A refusal is a clinical decision and a miss is a failure, and both are recorded against the same
dose, so the mix only appears when the outcomes are counted separately.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_outcomes
from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_medication(database: Database) -> None:
    """One medicine on the seeded client's list."""
    medication_store.insert_medication(
        database,
        Medication(
            id="med_1",
            client_id=CLIENT_ID,
            name="Paracetamol",
            dose="500mg",
            route=MedRoute.ORAL,
            due_minute=8 * 60,
            starts_on=date(2026, 1, 1),
            ends_on=None,
            instructions="with water",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_dose(database: Database, *, due_on: date, outcome: MedOutcome, key: str) -> None:
    """One dose with the outcome somebody recorded against it."""
    medication_store.insert_event(
        database,
        MedicationEvent(
            id=f"medev_{key}",
            medication_id="med_1",
            client_id=CLIENT_ID,
            visit_id=None,
            due_on=due_on,
            outcome=outcome,
            note="",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_the_outcomes_are_counted_apart(database: Database, seeded: None) -> None:
    a_medication(database)
    a_dose(database, due_on=date(2026, 3, 2), outcome=MedOutcome.GIVEN, key="1")
    a_dose(database, due_on=date(2026, 3, 3), outcome=MedOutcome.REFUSED, key="2")

    report = medication_outcomes.medication_outcomes(database, **WINDOW)

    assert report.doses == 2
    assert report.doses_for(str(MedOutcome.REFUSED)) == 1
    assert report.rows[0].share_bp(total=report.doses) == 5_000


def test_a_window_with_no_doses_has_no_share(database: Database, seeded: None) -> None:
    report = medication_outcomes.medication_outcomes(database, **WINDOW)

    assert report.rows == ()
    assert report.doses == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_outcomes.medication_outcomes(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "medication-outcomes", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "medication-outcomes",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "outcome,doses,share_bp"
