"""The visits that stopped early: the line, the minutes, and the reason.

A short visit is the one the completion rule made explain itself, so the tests pin the
line from both sides, the minutes the client did not get, and the carer the report names.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import short_visits
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def test_a_visit_twenty_minutes_short_is_counted(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=40)

    rows = short_visits.short_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [(row.booked_minutes, row.delivered, row.shortfall) for row in rows] == [(60, 40, 20)]
    assert rows[0].carer_reference == "CAR-001"


def test_five_minutes_short_is_rounding(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=55)

    rows = short_visits.short_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_the_share_is_of_the_minutes_that_were_booked(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=40)

    summary = short_visits.summarise(
        short_visits.short_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    )

    assert summary.visits == 1
    assert summary.shortfall_minutes == 20
    assert summary.booked_minutes == 60
    assert summary.shortfall_bp == 3_333


def test_a_visit_with_no_reason_says_so(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=20)

    rows = short_visits.short_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows[0].reason == "no reason recorded"


def test_the_short_visits_split_per_carer(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=40)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 17), minutes=30)

    rows = short_visits.short_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))
    carers = short_visits.by_carer(rows)

    assert [(row.carer_reference, row.visits, row.shortfall_minutes) for row in carers] == [
        ("CAR-001", 2, 50)
    ]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        short_visits.short_visits(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "short-visits", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["visits"] == 0
    assert payload["shortfall_minutes"] == 0
    assert payload["short"] == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "short-visits", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client,carer,date,booked,delivered,short,reason"


def test_the_carers_read_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "short-visits",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-carer",
    )

    assert rows == []
