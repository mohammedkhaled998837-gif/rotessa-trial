"""What a carer is contracted for against what the rota gave them.

The comparison is an average week, not a total, so a window of two weeks halves the
rostered minutes and a carer the rota never reached keeps their row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_contracts
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_of(database: Database, *, day_on: date, minutes: int) -> None:
    """A completed visit booked for a length, which is what the rota gave the carer."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{day_on.isoformat()}_{minutes}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=day_on,
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=minutes,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_carer_the_rota_never_reached_is_fully_short(database: Database, seeded: None) -> None:
    report = carer_contracts.carer_contracts(database, start=date(2026, 3, 2), end=date(2026, 3, 8))

    assert report.weeks == 1
    row = report.carers[0]
    assert (row.carer_reference, row.contracted_minutes, row.rostered_minutes) == (
        "CAR-001",
        900,
        0,
    )
    assert row.difference_minutes == -900
    assert report.short_minutes == 900


def test_the_comparison_is_an_average_week(database: Database, seeded: None) -> None:
    a_visit_of(database, day_on=date(2026, 3, 2), minutes=600)

    report = carer_contracts.carer_contracts(
        database, start=date(2026, 3, 2), end=date(2026, 3, 15)
    )

    row = report.carers[0]
    assert report.weeks == 2
    assert row.rostered_minutes == 300
    assert row.difference_minutes == -600


def test_a_carer_over_their_contract_reads_as_over(database: Database, seeded: None) -> None:
    a_visit_of(database, day_on=date(2026, 3, 2), minutes=600)
    a_visit_of(database, day_on=date(2026, 3, 3), minutes=600)

    report = carer_contracts.carer_contracts(database, start=date(2026, 3, 2), end=date(2026, 3, 8))

    row = report.carers[0]
    assert row.difference_minutes == 300
    assert not row.short
    assert report.short_minutes == 0


def test_an_unassigned_visit_is_not_in_the_rota(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), state=VisitState.PLANNED)

    report = carer_contracts.carer_contracts(database, start=date(2026, 3, 2), end=date(2026, 3, 8))

    assert report.carers[0].rostered_minutes == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_contracts.carer_contracts(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "carer-contracts", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert [(row["carer"], row["weeks"], row["difference_minutes"]) for row in rows] == [
        ("CAR-0001", 1, -600)
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "carer-contracts", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer,name,contracted_minutes,rostered_minutes,difference_minutes"
    )
    assert out.splitlines()[1].startswith("CAR-0001,Nadia Haddad,600,0,")
