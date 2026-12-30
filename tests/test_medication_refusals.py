"""Which clients refuse their medicine, and how often.

A refusal is counted where the outcome says so; a dose withheld is a clinical decision or a supply
problem, and it is counted beside the refusals rather than inside them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_refusals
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


def a_dose(
    database: Database, *, outcome: MedOutcome, key: str, due_on: date = date(2026, 3, 4)
) -> None:
    """One dose with the outcome recorded against it."""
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


def test_a_refusal_is_counted_against_its_client(database: Database, seeded: None) -> None:
    a_medication(database)
    a_dose(database, outcome=MedOutcome.GIVEN, key="1")
    a_dose(database, outcome=MedOutcome.REFUSED, key="2", due_on=date(2026, 3, 5))

    report = medication_refusals.medication_refusals(database, **WINDOW)

    assert report.rows[0].doses == 2
    assert report.rows[0].refused == 1
    assert report.rows[0].refused_bp == 5_000
    assert report.refused == 1


def test_a_client_who_refused_nothing_is_not_in_the_list(database: Database, seeded: None) -> None:
    a_medication(database)
    a_dose(database, outcome=MedOutcome.GIVEN, key="1")

    assert medication_refusals.medication_refusals(database, **WINDOW).rows == ()


def test_a_withheld_dose_is_counted_beside_the_refusals(database: Database, seeded: None) -> None:
    a_medication(database)
    a_dose(database, outcome=MedOutcome.REFUSED, key="1")
    a_dose(database, outcome=MedOutcome.WITHHELD, key="2", due_on=date(2026, 3, 5))

    report = medication_refusals.medication_refusals(database, **WINDOW)

    assert report.rows[0].refused == 1
    assert report.rows[0].withheld == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_refusals.medication_refusals(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "medication-refusals", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "medication-refusals",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("client_reference,client_name,doses,refused,withheld,refused_bp")
