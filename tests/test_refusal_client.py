"""Which clients refused their medicine, and what share of their doses that was.

A refusal is a recorded dose with the refused outcome, and the share is of every dose recorded.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refusal_client
from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_medication(database: Database) -> str:
    """One prescription for the seeded client to record doses against."""
    medication_store.insert_medication(
        database,
        Medication(
            id="med_1",
            client_id=CLIENT_ID,
            name="ramipril",
            dose="5mg",
            route=MedRoute.ORAL,
            due_minute=480,
            starts_on=date(2025, 1, 1),
            ends_on=None,
            instructions="with breakfast",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "med_1"


def an_event(database: Database, *, suffix: str, on: date, outcome: MedOutcome) -> None:
    """One recorded dose for the seeded client."""
    medication_store.insert_event(
        database,
        MedicationEvent(
            id=f"mev_{suffix}",
            medication_id="med_1",
            client_id=CLIENT_ID,
            visit_id=None,
            due_on=on,
            outcome=outcome,
            note="",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_a_client_who_refused_is_counted_with_their_share(database: Database, seeded: None) -> None:
    a_medication(database)
    an_event(database, suffix="a", on=date(2026, 1, 5), outcome=MedOutcome.REFUSED)
    an_event(database, suffix="b", on=date(2026, 1, 6), outcome=MedOutcome.GIVEN)
    an_event(database, suffix="c", on=date(2026, 1, 7), outcome=MedOutcome.GIVEN)

    report = refusal_client.refusal_client(database, **WINDOW)

    assert report.clients == 1
    assert report.refused == 1
    assert report.rows[0].doses == 3
    assert report.rows[0].share == pytest.approx(1 / 3)


def test_a_client_who_gave_every_dose_is_not_counted(database: Database, seeded: None) -> None:
    a_medication(database)
    an_event(database, suffix="d", on=date(2026, 1, 8), outcome=MedOutcome.GIVEN)

    report = refusal_client.refusal_client(database, **WINDOW)

    assert report.rows == ()
    assert report.refused == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        refusal_client.refusal_client(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "refusal-client", "--from", "2026-01-01", "--to", "2026-01-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "refusal-client", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,refused,doses,share"
