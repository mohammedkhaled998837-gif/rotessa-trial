"""Active medicines with nothing written about how they are given."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_no_instructions
from rotessa.specs.enums import MedRoute, MedStatus
from rotessa.store import medication as med_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_medicine(database: Database, *, instructions: str) -> None:
    """One active medicine for the seeded client."""
    med_store.insert_medication(
        database,
        med_store.med_to_record(
            {
                "id": "med_one",
                "client_id": CLIENT_ID,
                "name": "ramipril",
                "dose": "5mg",
                "route": str(MedRoute.ORAL),
                "due_minute": 480,
                "starts_on": "2026-01-01",
                "ends_on": None,
                "instructions": instructions,
                "status": str(MedStatus.ACTIVE),
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def test_a_medicine_with_no_instructions_is_listed(database: Database, seeded: None) -> None:
    a_medicine(database, instructions="")

    report = medication_no_instructions.medication_no_instructions(database)

    assert report.medicines == 1
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.rows[0].name == "ramipril"


def test_a_medicine_with_instructions_is_left_out(database: Database, seeded: None) -> None:
    a_medicine(database, instructions="with breakfast")

    assert medication_no_instructions.medication_no_instructions(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "medication-no-instructions")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "medication-no-instructions", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("client_reference,client_name,name,dose,due_minute,starts_on")
