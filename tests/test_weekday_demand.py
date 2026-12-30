"""The shape of the week: which days the care falls on, and how well each is covered.

The report is read to plan a rota, so the tests pin the weekday a visit lands on, the
states that count as covered, and the day the agency does not work at all.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import weekday_demand
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def test_a_completed_visit_covers_its_weekday(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)

    rows = weekday_demand.weekday_demand(database, start=MONDAY, end=MONDAY + date.resolution * 6)

    monday = rows[0]
    assert monday.weekday == "Monday"
    assert (monday.scheduled, monday.covered) == (1, 1)
    assert monday.cover_bp == 10_000


def test_a_missed_visit_is_scheduled_and_not_covered(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)

    rows = weekday_demand.weekday_demand(database, start=MONDAY, end=MONDAY + date.resolution * 6)

    assert (rows[0].scheduled, rows[0].covered, rows[0].missed) == (1, 0, 1)
    assert rows[0].cover_bp == 0


def test_a_day_the_agency_does_not_work_keeps_its_row(database: Database, seeded: None) -> None:
    rows = weekday_demand.weekday_demand(database, start=MONDAY, end=MONDAY + date.resolution * 6)

    assert [row.weekday for row in rows] == [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    assert all(row.scheduled == 0 for row in rows)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        weekday_demand.weekday_demand(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    rows = json_ok(
        capsys, "report", "visits-by-weekday", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert rows[0]["weekday"] == "Monday"
    assert rows[0]["scheduled"] == 1
    assert rows[0]["covered"] == 1


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visits-by-weekday",
        "--from",
        "2026-03-02",
        "--to",
        "2026-03-08",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "weekday,scheduled,covered,missed,cancelled,cover_percent"
    assert out.splitlines()[1] == "Monday,1,1,0,0,100.00"
