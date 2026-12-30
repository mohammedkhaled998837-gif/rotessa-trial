"""The visits a change of schedule would strand, and every path that refuses it.

Leave, a weekly pattern and a client's pause all take time out of the diary. The rule that a visit
already written into that time is refused lives in the writers, so the command, the domain function
and a direct call to the store all refuse the same way.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carers as carer_service
from rotessa.errors import RuleError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as client_store
from rotessa.store import stranded
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.cli_harness import run, seed
from tests.factories import CARER_ID, CLIENT_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)
TUESDAY = date(2026, 3, 17)


def test_the_query_finds_the_visits_a_change_would_strand(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)

    found = stranded.stranded(database, start=MONDAY, end=MONDAY + (TUESDAY - MONDAY) * 2)

    assert len(found) == 1


def test_a_finished_visit_is_not_stranded(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.COMPLETED)

    assert stranded.stranded(database, start=MONDAY, end=TUESDAY) == []


def test_the_writer_refuses_leave_that_strands_a_visit(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)

    with pytest.raises(RuleError) as caught:
        carer_store.add_unavailability(
            database,
            entry_id="una_one",
            carer_id=CARER_ID,
            starts_on=TUESDAY,
            ends_on=TUESDAY,
            reason="annual leave",
            updated_at=CLOCK.now().isoformat(),
        )

    assert "already has 1 visit(s)" in caught.value.message
    assert carer_store.unavailable_between(database, start=TUESDAY, end=TUESDAY) == {}


def test_the_writer_can_release_what_it_would_strand(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)

    released = carer_store.add_unavailability(
        database,
        entry_id="una_two",
        carer_id=CARER_ID,
        starts_on=TUESDAY,
        ends_on=TUESDAY,
        reason="annual leave",
        release=True,
        updated_at=CLOCK.now().isoformat(),
    )

    assert released == (visit.id,)
    assert visit_store.get(database, visit.id).carer_id is None


def test_the_domain_function_refuses_the_same_leave(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)

    with pytest.raises(RuleError) as caught:
        carer_service.add_leave(
            database,
            CLOCK,
            carer_id=CARER_ID,
            starts_on=TUESDAY,
            ends_on=TUESDAY,
            reason="annual leave",
            actor="manager",
        )

    assert "--release" in (caught.value.hint or "")


def test_the_command_line_refuses_the_same_leave(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    """The command goes through the same writer, so it refuses with the same words."""
    seed(capsys)
    with Database.open(Path(desk)) as opened:
        client = client_store.find_client(opened, "CLI-0001")
        carer = carer_store.find(opened, "CAR-0001")
        assert client is not None and carer is not None
        visit_store.insert(
            opened,
            visit_store.to_record(
                {
                    "id": "vis_cli",
                    "client_id": client.id,
                    "plan_visit_id": None,
                    "carer_id": carer.id,
                    "visit_date": "2026-03-17",
                    "window_start_minute": 540,
                    "window_end_minute": 600,
                    "duration_minutes": 60,
                    "task": "personal care",
                    "required_skill": None,
                    "state": str(VisitState.ASSIGNED),
                    "started_at": None,
                    "completed_at": None,
                    "minutes_delivered": None,
                    "outcome_note": None,
                    "created_at": CLOCK.now().isoformat(),
                    "updated_at": CLOCK.now().isoformat(),
                }
            ),
        )

    status, _, err = run(
        capsys,
        "carer",
        "leave",
        "CAR-0001",
        "--from",
        "2026-03-17",
        "--to",
        "2026-03-17",
        "--reason",
        "annual leave",
    )

    assert status != 0
    assert "already has 1 visit(s)" in err


def test_the_writer_refuses_a_pause_that_strands_a_visit(database: Database, seeded: None) -> None:
    """A pause takes days out of the diary, so it refuses the visits already inside it."""
    from rotessa.store import pauses as pause_store
    from rotessa.store.records import ClientPause

    a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)
    record = ClientPause(
        id="pau_one",
        client_id=CLIENT_ID,
        starts_on=TUESDAY,
        ends_on=TUESDAY,
        reason="hospital",
        created_at=CLOCK.now(),
        created_by="manager",
    )

    with pytest.raises(RuleError) as caught:
        pause_store.insert(database, record, updated_at=CLOCK.now().isoformat())

    assert "already has 1 visit(s) booked in the pause" in caught.value.message
    assert pause_store.overlapping(database, client_id=CLIENT_ID, start=TUESDAY, end=TUESDAY) == []


def test_a_pause_can_release_what_it_would_strand(database: Database, seeded: None) -> None:
    from rotessa.store import pauses as pause_store
    from rotessa.store.records import ClientPause

    visit = a_visit(database, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)
    record = ClientPause(
        id="pau_two",
        client_id=CLIENT_ID,
        starts_on=TUESDAY,
        ends_on=TUESDAY,
        reason="hospital",
        created_at=CLOCK.now(),
        created_by="manager",
    )

    released = pause_store.insert(
        database, record, release=True, updated_at=CLOCK.now().isoformat()
    )

    assert released == (visit.id,)
    assert visit_store.get(database, visit.id).carer_id is None
