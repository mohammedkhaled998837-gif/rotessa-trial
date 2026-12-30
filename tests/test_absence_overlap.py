"""Carers who are away twice on the same days."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence_overlap
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_absence(
    database: Database,
    *,
    absence_id: str,
    starts_on: date,
    ends_on: date | None,
    kind: AbsenceKind = AbsenceKind.SICKNESS,
) -> None:
    """One spell off for the seeded carer."""
    absence_store.insert(
        database,
        Absence(
            id=absence_id,
            carer_id=CARER_ID,
            kind=kind,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=None,
            interviewed_by="",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_two_overlapping_spells_are_listed(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_1", starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 12))
    an_absence(database, absence_id="abs_2", starts_on=date(2026, 1, 10), ends_on=date(2026, 1, 16))

    report = absence_overlap.absence_overlap(database)

    assert report.pairs == 1
    assert report.rows[0].carer_reference == "CAR-001"


def test_an_open_spell_swallows_a_later_one(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_3", starts_on=date(2026, 1, 5), ends_on=None)
    an_absence(database, absence_id="abs_4", starts_on=date(2026, 2, 2), ends_on=date(2026, 2, 6))

    report = absence_overlap.absence_overlap(database)

    assert report.pairs == 1
    assert report.rows[0].first_end is None


def test_back_to_back_spells_are_not_an_overlap(database: Database, seeded: None) -> None:
    an_absence(database, absence_id="abs_5", starts_on=date(2026, 1, 5), ends_on=date(2026, 1, 9))
    an_absence(database, absence_id="abs_6", starts_on=date(2026, 1, 10), ends_on=date(2026, 1, 16))

    assert absence_overlap.absence_overlap(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "absence-overlap"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "absence-overlap", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,first_kind,first_start,first_end,second_kind,second_start,second_end"
    )
