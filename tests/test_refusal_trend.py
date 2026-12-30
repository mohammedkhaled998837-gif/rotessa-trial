"""How often medicine was refused, month by month.

Every recorded dose is the denominator, so a month that recorded fewer doses cannot look better by
being quiet.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refusal_trend
from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store import medication as medication_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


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


def test_each_month_carries_its_own_share(database: Database, seeded: None) -> None:
    a_medication(database)
    a_dose(database, due_on=date(2026, 1, 5), outcome=MedOutcome.REFUSED, key="1")
    a_dose(database, due_on=date(2026, 1, 6), outcome=MedOutcome.GIVEN, key="2")
    a_dose(database, due_on=date(2026, 3, 5), outcome=MedOutcome.GIVEN, key="3")

    report = refusal_trend.refusal_trend(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 1, 1), date(2026, 3, 1)]
    assert report.rows[0].refused_bp == 5_000
    assert report.rows[1].refused_bp == 0
    assert report.refused == 1
    assert report.doses == 3


def test_a_window_with_no_doses_has_no_rows(database: Database, seeded: None) -> None:
    assert refusal_trend.refusal_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        refusal_trend.refusal_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "refusal-trend", "--from", "2026-01-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "refusal-trend", "--from", "2026-01-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,doses,refused,withheld,refused_bp"
