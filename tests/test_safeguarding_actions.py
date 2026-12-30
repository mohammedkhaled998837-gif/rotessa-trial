"""Promised safeguarding actions and whether they were done on time.

An agency can close every incident while the actions it promised sit past their due date.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import safeguarding_actions
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_incident(database: Database, *, suffix: str, occurred_on: date) -> str:
    """One incident for the seeded client."""
    incident_id = f"inc_{suffix}"
    incident_store.insert(
        database,
        Incident(
            id=incident_id,
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=occurred_on,
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.LOW,
            summary="slipped in the bathroom",
            action_taken="helped up, family called",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )
    return incident_id


def an_action(
    database: Database,
    *,
    incident_id: str,
    suffix: str,
    due_on: date,
    done_on: date | None = None,
) -> None:
    """One action promised for an incident."""
    incident_store.insert_action(
        database,
        IncidentAction(
            id=f"act_{suffix}",
            incident_id=incident_id,
            description="grab rail fitted",
            owner="manager",
            due_on=due_on,
            done_on=done_on,
            done_by=None if done_on is None else "manager",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_an_action_done_after_its_due_day_counts_as_late(database: Database, seeded: None) -> None:
    incident_id = an_incident(database, suffix="a", occurred_on=date(2026, 1, 8))
    an_action(
        database,
        incident_id=incident_id,
        suffix="a1",
        due_on=date(2026, 1, 12),
        done_on=date(2026, 1, 12),
    )
    an_action(
        database,
        incident_id=incident_id,
        suffix="a2",
        due_on=date(2026, 1, 12),
        done_on=date(2026, 1, 20),
    )
    an_action(database, incident_id=incident_id, suffix="a3", due_on=date(2026, 1, 30))

    report = safeguarding_actions.safeguarding_actions(database, **WINDOW)

    january = report.months[0]
    assert (january.incidents, january.actions, january.done) == (1, 3, 2)
    assert january.late == 1
    assert january.outstanding == 1
    assert january.on_time_share == 0.5
    assert [action.id for action in report.outstanding_actions] == ["act_a3"]


def test_a_month_with_no_incidents_counts_as_zero(database: Database, seeded: None) -> None:
    an_incident(database, suffix="b", occurred_on=date(2026, 1, 3))

    report = safeguarding_actions.safeguarding_actions(database, **WINDOW)

    assert [month.incidents for month in report.months] == [1, 0]
    assert report.months[1].on_time_share is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        safeguarding_actions.safeguarding_actions(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "safeguarding-actions", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "safeguarding-actions",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,incidents,actions,done,late,outstanding,on_time_share")
