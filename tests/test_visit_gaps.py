"""The time between one visit and the next: the gaps a rota pays for.

The gap is read from the booked windows, so the tests pin two visits on one day, the order
they are read in, and the day a carer had a single visit and therefore no gap at all.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_gaps
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def a_visit_at(database: Database, *, start_minute: int, end_minute: int) -> Visit:
    """A completed visit with a booked window on the same day."""
    visit = Visit(
        id=f"vis_gap_{start_minute}_{end_minute}",
        client_id=CLIENT_ID,
        plan_visit_id=None,
        carer_id=CARER_ID,
        visit_date=MONDAY,
        window_start_minute=start_minute,
        window_end_minute=end_minute,
        duration_minutes=end_minute - start_minute,
        task="personal care",
        required_skill=None,
        state=VisitState.COMPLETED,
        started_at=CLOCK.now(),
        completed_at=CLOCK.now(),
        minutes_delivered=end_minute - start_minute,
        outcome_note=None,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    visit_store.insert(database, visit)
    return visit


def test_the_gap_is_the_time_between_two_windows(database: Database, seeded: None) -> None:
    a_visit_at(database, start_minute=9 * 60, end_minute=10 * 60)
    a_visit_at(database, start_minute=10 * 60 + 30, end_minute=11 * 60 + 30)

    report = visit_gaps.visit_gaps(database, start=MONDAY, end=MONDAY)

    assert report.carers[0].gap_minutes == 30
    assert report.carers[0].visits == 2
    assert report.carers[0].days == 1


def test_a_single_visit_leaves_no_gap(database: Database, seeded: None) -> None:
    a_visit_at(database, start_minute=9 * 60, end_minute=10 * 60)

    report = visit_gaps.visit_gaps(database, start=MONDAY, end=MONDAY)

    assert report.carers[0].gap_minutes == 0
    assert report.gap_minutes == 0


def test_overlapping_visits_do_not_make_a_negative_gap(database: Database, seeded: None) -> None:
    a_visit_at(database, start_minute=9 * 60, end_minute=10 * 60)
    a_visit_at(database, start_minute=9 * 60 + 30, end_minute=10 * 60 + 30)

    report = visit_gaps.visit_gaps(database, start=MONDAY, end=MONDAY)

    assert report.carers[0].gap_minutes == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_gaps.visit_gaps(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(capsys, "report", "visit-gaps", "--from", "2026-03-02", "--to", "2026-03-08")

    assert payload["gap_minutes"] == 0
    assert payload["carers"] == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-gaps", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer,days,visits,gap_minutes,average_gap_minutes"
