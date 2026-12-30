"""How many visits make up a carer's day.

The round is what a coordinator can move, so the tests pin a working day as a day with a
visit on it, the visits a day holds, and the carer who had one visit a day.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import round_size
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def test_two_visits_on_one_day_are_a_round_of_two(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=30)

    rows = round_size.round_size(database, start=MONDAY, end=MONDAY)

    assert (rows[0].days, rows[0].visits, rows[0].visits_a_day) == (1, 2, 2)


def test_a_working_day_is_a_day_with_a_visit_on_it(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 18), minutes=60)

    rows = round_size.round_size(database, start=MONDAY, end=MONDAY + date.resolution * 6)

    assert (rows[0].days, rows[0].visits, rows[0].visits_a_day) == (2, 2, 1)


def test_the_minutes_of_a_visit_are_the_delivered_ones(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=45)

    rows = round_size.round_size(database, start=MONDAY, end=MONDAY)

    assert rows[0].minutes_a_visit == 45


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        round_size.round_size(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(capsys, "report", "round-size", "--from", "2026-03-02", "--to", "2026-03-08")

    assert payload == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "round-size", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer,days,visits,visits_a_day,minutes_a_visit"
