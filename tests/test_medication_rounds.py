"""How big the medicine rounds are.

Doses are counted from the prescriptions in force, so a medicine that started halfway
through the window contributes only its own days.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication_rounds
from rotessa.errors import InputError
from rotessa.specs.enums import MedRoute, MedStatus
from rotessa.store import medication as med_store
from rotessa.store.database import Database
from rotessa.store.records import Medication
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_medicine(
    database: Database, *, due_minute: int, starts_on: date, ends_on: date | None = None
) -> None:
    """One standing prescription at a time of day."""
    med_store.insert_medication(
        database,
        Medication(
            id=f"med_{due_minute}_{starts_on.isoformat()}",
            client_id=CLIENT_ID,
            name="Furosemide",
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


def test_the_rounds_are_split_by_part_of_the_day(database: Database, seeded: None) -> None:
    a_medicine(database, due_minute=8 * 60, starts_on=date(2026, 3, 1))
    a_medicine(database, due_minute=20 * 60, starts_on=date(2026, 3, 1))

    report = medication_rounds.medication_rounds(
        database, start=date(2026, 3, 1), end=date(2026, 3, 7)
    )

    counted = {band.band: band.doses for band in report.bands}
    assert counted["morning"] == 7
    assert counted["evening"] == 7
    assert report.days == 7
    assert report.doses == 14


def test_a_medicine_that_started_late_counts_its_own_days(database: Database, seeded: None) -> None:
    a_medicine(database, due_minute=8 * 60, starts_on=date(2026, 3, 5))

    report = medication_rounds.medication_rounds(
        database, start=date(2026, 3, 1), end=date(2026, 3, 7)
    )

    assert report.doses == 3


def test_the_doses_a_day_is_a_share_of_the_window(database: Database, seeded: None) -> None:
    a_medicine(database, due_minute=8 * 60, starts_on=date(2026, 3, 1))

    report = medication_rounds.medication_rounds(
        database, start=date(2026, 3, 1), end=date(2026, 3, 4)
    )

    morning = next(band for band in report.bands if band.band == "morning")
    assert morning.doses_a_day_bp == 100


def test_the_empty_rounds_keep_their_rows(database: Database, seeded: None) -> None:
    report = medication_rounds.medication_rounds(
        database, start=date(2026, 3, 1), end=date(2026, 3, 4)
    )

    assert [band.band for band in report.bands] == ["night", "morning", "afternoon", "evening"]
    assert report.doses == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        medication_rounds.medication_rounds(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "medication-rounds", "--from", "2026-03-01", "--to", "2026-03-07"
    )

    assert [row["band"] for row in rows] == ["night", "morning", "afternoon", "evening"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "medication-rounds",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-07",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "band,doses,clients,days,doses_a_day_bp"
    assert len(out.splitlines()) == 5
