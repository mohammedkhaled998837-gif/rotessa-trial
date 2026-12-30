"""The care that did not happen, and what the missed part was worth.

A missed visit is care that was owed and did not happen; a cancelled one was called off,
so it is counted and left out of the value rather than added to it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import lost_visits
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_a_missed_visit_is_priced_at_the_funder_rate(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), state=VisitState.MISSED)

    report = lost_visits.lost_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.missed_visits, row.missed_minutes, row.rate_cents) == (1, 60, 2_400)
    assert row.value_cents == 2_400
    assert report.value_cents == 2_400


def test_a_cancelled_visit_is_counted_but_not_priced(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), state=VisitState.CANCELLED)

    report = lost_visits.lost_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.cancelled_visits, row.cancelled_minutes) == (1, 60)
    assert row.value_cents == 0
    assert report.cancelled_minutes == 60


def test_a_delivered_visit_is_not_lost(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), state=VisitState.COMPLETED)

    report = lost_visits.lost_visits(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.clients == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        lost_visits.lost_visits(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "lost-visits", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "lost-visits", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == [
        "client,name,missed_visits,missed_minutes,cancelled_visits,cancelled_minutes,value_cents"
    ]
