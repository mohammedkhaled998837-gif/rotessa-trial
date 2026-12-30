"""Who has been away, how often and for how long.

A pattern belongs to a person, so the tests pin the spells a carer had in the window, the
days only inside it, and the carer with three short spells coming before one long one.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence as absence_service
from rotessa.domain import absence_by_carer
from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_absence(
    database: Database,
    *,
    starts_on: date,
    ends_on: date | None,
) -> None:
    """A stretch a carer was away."""
    absence_service.record(
        database,
        CLOCK,
        carer_id=CARER_ID,
        kind=AbsenceKind.SICKNESS,
        starts_on=starts_on,
        ends_on=ends_on,
        actor="coordinator",
    )


def test_a_spell_is_counted_with_the_days_inside_the_window(
    database: Database, seeded: None
) -> None:
    an_absence(database, starts_on=date(2026, 3, 2), ends_on=date(2026, 3, 6))

    rows = absence_by_carer.absence_by_carer(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert [(row.carer_reference, row.spells, row.days) for row in rows] == [("CAR-001", 1, 5)]
    assert rows[0].average_spell_days == 5


def test_only_the_days_inside_the_window_are_counted(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 2, 20), ends_on=date(2026, 3, 4))

    rows = absence_by_carer.absence_by_carer(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert rows[0].days == 4


def test_three_short_spells_come_before_one_long_one(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 2), ends_on=date(2026, 3, 3))
    an_absence(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 10))
    an_absence(database, starts_on=date(2026, 3, 4), ends_on=date(2026, 3, 8))

    rows = absence_by_carer.absence_by_carer(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert (rows[0].spells, rows[0].days) == (3, 9)
    assert rows[0].average_spell_days == 3


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        absence_by_carer.absence_by_carer(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "absence-by-carer", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "absence-by-carer", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer,spells,days,average_spell_days"
