"""Active medicines that never run out."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_no_end
from rotessa.specs.enums import MedRoute, MedStatus
from rotessa.store import medication as med_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_medicine(database: Database, *, ends_on: str | None) -> None:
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
                "ends_on": ends_on,
                "instructions": "with breakfast",
                "status": str(MedStatus.ACTIVE),
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def test_a_medicine_with_no_end_date_is_listed(database: Database, seeded: None) -> None:
    a_medicine(database, ends_on=None)

    report = medication_no_end.medication_no_end(database)

    assert report.medicines == 1
    assert report.rows[0].client_reference == "CLI-0001"


def test_a_medicine_with_an_end_date_is_left_out(database: Database, seeded: None) -> None:
    a_medicine(database, ends_on="2026-06-01")

    assert medication_no_end.medication_no_end(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "medication-no-end")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "medication-no-end", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,name,dose,starts_on"
