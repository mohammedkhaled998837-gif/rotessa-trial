"""Who is holding the supervision conversations, and how many each of them holds.

The carers counted are the ones a supervisor actually spoke to, not the carers on a team,
because the team is not recorded anywhere.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervisor_load
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, EmploymentType, SupervisionKind
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_second_carer(database: Database) -> str:
    """Another carer on the books."""
    carer_store.insert(
        database,
        Carer(
            id="car_2",
            reference="CAR-0002",
            name="Rosa Pike",
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=600,
            pay_rate_cents=1_600,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "car_2"


def a_conversation(
    database: Database, *, carer_id: str, supervisor: str, held_on: date, key: str
) -> None:
    """One supervision conversation."""
    supervision_store.insert(
        database,
        Supervision(
            id=f"sup_{key}",
            carer_id=carer_id,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=held_on,
            supervisor=supervisor,
            notes="",
            next_due_on=held_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_busiest_supervisor_reads_first(database: Database, seeded: None) -> None:
    other = a_second_carer(database)
    a_conversation(
        database, carer_id=CARER_ID, supervisor="Dana", held_on=date(2026, 3, 2), key="a"
    )
    a_conversation(database, carer_id=other, supervisor="Dana", held_on=date(2026, 3, 3), key="b")
    a_conversation(
        database, carer_id=CARER_ID, supervisor="Ivan", held_on=date(2026, 3, 4), key="c"
    )

    report = supervisor_load.supervisor_load(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert [(row.supervisor, row.conversations, row.carers) for row in report.supervisors] == [
        ("Dana", 2, 2),
        ("Ivan", 1, 1),
    ]
    assert report.conversations == 3


def test_a_conversation_with_no_supervisor_is_named(database: Database, seeded: None) -> None:
    a_conversation(database, carer_id=CARER_ID, supervisor="  ", held_on=date(2026, 3, 2), key="a")

    report = supervisor_load.supervisor_load(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.supervisors[0].supervisor == supervisor_load.UNRECORDED


def test_a_conversation_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    a_conversation(
        database, carer_id=CARER_ID, supervisor="Dana", held_on=date(2026, 2, 2), key="a"
    )

    report = supervisor_load.supervisor_load(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.supervisors == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervisor_load.supervisor_load(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervisor-load", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "supervisor-load", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["supervisor,conversations,carers"]
