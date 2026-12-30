"""What a visit is worth against what it costs, by how long it is.

The value is the booked minutes at the funder's rate and the cost the same minutes at the
carer's, so the difference is what a visit of that length leaves.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_value
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_of(database: Database, *, minutes: int) -> None:
    """A completed visit booked for a length."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{minutes}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=minutes,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_long_visit_leaves_more_than_a_short_one(database: Database, seeded: None) -> None:
    a_visit_of(database, minutes=15)
    a_visit_of(database, minutes=60)

    report = visit_value.visit_value(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    short = next(band for band in report.bands if band.band == "under 30")
    hour = next(band for band in report.bands if band.band == "60 to 89")
    assert short.margin_cents == 600 - 375
    assert hour.margin_cents == 2_400 - 1_500
    assert hour.margin_per_hour_cents == 900


def test_every_band_keeps_its_row(database: Database, seeded: None) -> None:
    report = visit_value.visit_value(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [band.band for band in report.bands] == [
        "under 30",
        "30 to 44",
        "45 to 59",
        "60 to 89",
        "90 and over",
    ]
    assert report.visits == 0
    assert report.bands[0].margin_per_hour_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_value.visit_value(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "visit-value", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["band"] for row in rows] == [
        "under 30",
        "30 to 44",
        "45 to 59",
        "60 to 89",
        "90 and over",
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-value", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "band,visits,minutes,billed_cents,pay_cents,margin_cents"
