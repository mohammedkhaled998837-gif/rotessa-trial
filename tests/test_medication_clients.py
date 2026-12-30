"""How much medicine each client is on.

Doses are counted from the prescriptions in force, so a medicine that started halfway
through the window contributes only its own days.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_clients
from rotessa.errors import InputError
from rotessa.specs.enums import MedRoute, MedStatus
from rotessa.store import medication as med_store
from rotessa.store.database import Database
from rotessa.store.records import Medication
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_medicine(
    database: Database,
    *,
    due_minute: int,
    starts_on: date = date(2026, 3, 1),
    ends_on: date | None = None,
    name: str = "Furosemide",
) -> None:
    """One standing prescription."""
    med_store.insert_medication(
        database,
        Medication(
            id=f"med_{name}_{due_minute}",
            client_id=CLIENT_ID,
            name=name,
            dose="20mg",
            route=MedRoute.ORAL,
            due_minute=due_minute,
            starts_on=starts_on,
            ends_on=ends_on,
            instructions="with water",
            status=MedStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_medicines_and_doses_are_added_up(database: Database, seeded: None) -> None:
    a_medicine(database, due_minute=8 * 60)
    a_medicine(database, due_minute=20 * 60, name="Amlodipine")

    report = medication_clients.medication_clients(
        database, start=date(2026, 3, 1), end=date(2026, 3, 7)
    )

    row = report.clients[0]
    assert (row.medicines, row.doses) == (2, 14)
    assert row.doses_a_day_bp == 200
    assert report.clients_seen == 1


def test_a_medicine_that_started_late_counts_its_own_days(database: Database, seeded: None) -> None:
    a_medicine(database, due_minute=8 * 60, starts_on=date(2026, 3, 6))

    report = medication_clients.medication_clients(
        database, start=date(2026, 3, 1), end=date(2026, 3, 7)
    )

    assert report.clients[0].doses == 2


def test_a_client_with_no_medicine_is_not_in_the_report(database: Database, seeded: None) -> None:
    report = medication_clients.medication_clients(
        database, start=date(2026, 3, 1), end=date(2026, 3, 7)
    )

    assert report.clients == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_clients.medication_clients(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "medication-clients", "--from", "2026-03-01", "--to", "2026-03-07"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "medication-clients",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-07",
        "--csv",
    )

    assert status == 0
    assert out.splitlines() == ["client,name,medicines,doses,days,doses_a_day_bp"]
