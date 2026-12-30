"""How often each carer's visits happen, and what the misses were worth.

A visit counts against the carer it was given to, in the states where somebody was expected, and
a miss is priced at what the client's contract pays for that care.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_reliability
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def test_a_completed_visit_counts_as_rostered_and_done(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=60)

    report = carer_reliability.carer_reliability(database, **WINDOW)

    assert report.rows[0].rostered == 1
    assert report.rows[0].completed == 1
    assert report.rows[0].missed == 0
    assert report.rows[0].missed_bp == 0


def test_a_missed_visit_is_counted_and_priced(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), state=VisitState.MISSED)

    report = carer_reliability.carer_reliability(database, **WINDOW)

    row = report.rows[0]
    assert row.rostered == 1
    assert row.missed == 1
    assert row.missed_minutes == 60
    assert row.missed_value_cents == 2_400
    assert row.missed_bp == 10_000
    assert report.missed_value_cents == 2_400


def test_a_visit_nobody_is_on_is_not_a_carers_miss(database: Database, seeded: None) -> None:
    a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 3, 3),
        state=VisitState.PLANNED,
        minutes=60,
    )

    assert carer_reliability.carer_reliability(database, **WINDOW).rows == ()


def test_the_worst_miss_rate_comes_first(database: Database, seeded: None) -> None:
    for day in (3, 4, 5):
        a_visit(database, CLOCK.now(), day_on=date(2026, 3, day), minutes=60)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 6), state=VisitState.MISSED)

    report = carer_reliability.carer_reliability(database, **WINDOW)

    assert report.rows[0].rostered == 4
    assert report.rows[0].missed_bp == 2_500
    assert report.missed == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_reliability.carer_reliability(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "carer-reliability", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "carer-reliability", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,rostered,completed,missed,missed_bp,"
        "missed_minutes,missed_value_cents"
    )
