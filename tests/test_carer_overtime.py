"""Which carers were rostered past their contracted hours.

Hours are the visits booked to the carer, read against the contract scaled to the window's weeks.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_overtime
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 14)}


def a_visit(database: Database, *, suffix: str, on: date, minutes: int) -> None:
    """One visit booked to the seeded carer."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=on,
            window_start_minute=0,
            window_end_minute=minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.ASSIGNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_carer_booked_past_the_contract_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, suffix="a", on=date(2026, 1, 5), minutes=1_000)
    a_visit(database, suffix="b", on=date(2026, 1, 12), minutes=1_000)

    report = carer_overtime.carer_overtime(database, **WINDOW)

    assert report.weeks == 2
    assert report.carers == 1
    assert report.rows[0].booked_minutes == 2_000
    assert report.rows[0].over_minutes == 200


def test_a_carer_inside_the_contract_is_not_listed(database: Database, seeded: None) -> None:
    a_visit(database, suffix="c", on=date(2026, 1, 6), minutes=60)

    report = carer_overtime.carer_overtime(database, **WINDOW)

    assert report.rows == ()
    assert report.over_minutes == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_overtime.carer_overtime(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "carer-overtime", "--from", "2026-01-01", "--to", "2026-01-14")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "carer-overtime", "--from", "2026-01-01", "--to", "2026-01-14", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("carer_reference,booked_minutes,contracted_minutes,over_minutes")
