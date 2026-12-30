"""The volume of care week by week: the week a visit belongs to, and the empty weeks.

A month can be well covered and still have had a bad week inside it, so the tests pin the
Monday a visit is counted under, the states that count as covered, and the week nobody
visited at all.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visits_by_week
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def test_a_visit_is_counted_in_the_week_that_holds_it(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)

    weeks = visits_by_week.visits_by_week(database, start=MONDAY, end=MONDAY + date.resolution * 6)

    assert weeks[0].week_start == MONDAY
    assert (weeks[0].scheduled, weeks[0].covered) == (1, 1)
    assert weeks[0].cover_bp == 10_000


def test_a_missed_visit_is_scheduled_and_not_covered(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)

    weeks = visits_by_week.visits_by_week(database, start=MONDAY, end=MONDAY + date.resolution * 6)

    assert (weeks[0].scheduled, weeks[0].covered, weeks[0].missed) == (1, 0, 1)


def test_a_week_nobody_visited_keeps_its_row(database: Database, seeded: None) -> None:
    weeks = visits_by_week.visits_by_week(database, start=MONDAY, end=MONDAY + date.resolution * 20)

    assert len(weeks) == 3
    assert all(week.scheduled == 0 for week in weeks)


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visits_by_week.visits_by_week(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    rows = json_ok(capsys, "report", "visits-by-week", "--from", "2026-03-02", "--to", "2026-03-08")

    assert rows[0]["week_of"] == "2026-03-02"
    assert rows[0]["covered"] == 1


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    status, out, _ = run(
        capsys, "report", "visits-by-week", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "week_of,scheduled,covered,missed,cancelled,cover_percent"
    assert out.splitlines()[1] == "2026-03-02,1,1,0,0,100.00"
