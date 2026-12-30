"""The doses nobody answered for: which ones count, and from when.

A dose is only a gap once its time has passed, so the tests pin the day a prescription is in
force, the dose with no answer against the one that has one, and the time of day the
question is being asked at.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication as medication_service
from rotessa.domain import medication_gaps
from rotessa.specs.enums import MedRoute
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
DAY = date(2026, 3, 16)


def a_prescription(database: Database, *, due_minute: int = 8 * 60, name: str = "Ramipril") -> None:
    """A medicine in force on the day the report is read."""
    medication_service.prescribe(
        database,
        CLOCK,
        client_id=CLIENT_ID,
        name=name,
        dose="5mg",
        route=MedRoute.ORAL,
        due_minute=due_minute,
        starts_on=date(2026, 3, 1),
        actor="nurse",
    )


def test_a_dose_with_no_answer_is_a_gap(database: Database, seeded: None) -> None:
    a_prescription(database)

    rows = medication_gaps.medication_gaps(database, on=DAY)

    assert [(row.client_reference, row.medication, row.due_at) for row in rows] == [
        ("CLI-0001", "Ramipril", "08:00")
    ]


def test_a_dose_that_is_not_due_yet_is_not_a_gap(database: Database, seeded: None) -> None:
    a_prescription(database, due_minute=20 * 60)

    rows = medication_gaps.medication_gaps(database, on=DAY, as_of_minute=12 * 60)

    assert rows == []


def test_a_dose_before_a_prescription_starts_is_not_due(database: Database, seeded: None) -> None:
    a_prescription(database)

    rows = medication_gaps.medication_gaps(database, on=date(2026, 2, 20))

    assert rows == []


def test_the_gaps_are_read_in_the_order_of_the_day(database: Database, seeded: None) -> None:
    a_prescription(database, due_minute=20 * 60, name="Evening")
    a_prescription(database, due_minute=8 * 60, name="Morning")

    rows = medication_gaps.medication_gaps(database, on=DAY)

    assert [row.medication for row in rows] == ["Morning", "Evening"]


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "medication-gaps", "--on", "2026-03-02")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "medication-gaps", "--on", "2026-03-02", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "due_at,client,medicine"
