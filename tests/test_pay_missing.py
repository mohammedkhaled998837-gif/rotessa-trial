"""Carers who delivered care nobody ran a pay line for.

A carer counts when they have completed visits in the window and no live pay line whose period
overlaps it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_missing
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(database: Database, *, visit_id: str, on: date, minutes: int) -> None:
    """One completed visit for the seeded carer."""
    visit_store.insert(
        database,
        visit_store.to_record(
            {
                "id": visit_id,
                "client_id": CLIENT_ID,
                "plan_visit_id": None,
                "carer_id": CARER_ID,
                "visit_date": on.isoformat(),
                "window_start_minute": 540,
                "window_end_minute": 600,
                "duration_minutes": minutes,
                "task": "personal care",
                "required_skill": None,
                "state": str(VisitState.COMPLETED),
                "started_at": None,
                "completed_at": None,
                "minutes_delivered": minutes,
                "outcome_note": None,
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def a_line(database: Database, *, period_start: date, period_end: date) -> None:
    """One live pay line for the seeded carer."""
    pay_store.insert_pay_line(
        database,
        pay_store.pay_line_to_record(
            {
                "id": "pay_one",
                "carer_id": CARER_ID,
                "period_start": period_start.isoformat(),
                "period_end": period_end.isoformat(),
                "visits": 1,
                "minutes": 60,
                "amount_cents": 1800,
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
                "paid_on": None,
                "paid_by": None,
                "payment_reference": None,
            }
        ),
    )


def test_a_carer_with_no_pay_line_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_one", on=date(2026, 1, 5), minutes=60)

    report = pay_missing.pay_missing(database, **WINDOW)

    assert report.carers == 1
    assert report.rows[0].carer_reference == carer_store.get(database, CARER_ID).reference
    assert report.rows[0].minutes == 60


def test_a_line_that_overlaps_the_window_covers_the_carer(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_two", on=date(2026, 1, 5), minutes=60)
    a_line(database, period_start=date(2026, 1, 26), period_end=date(2026, 2, 1))

    assert pay_missing.pay_missing(database, **WINDOW).rows == ()


def test_a_line_outside_the_window_does_not_cover_the_carer(
    database: Database, seeded: None
) -> None:
    a_visit(database, visit_id="vis_three", on=date(2026, 1, 5), minutes=60)
    a_line(database, period_start=date(2025, 12, 1), period_end=date(2025, 12, 7))

    assert pay_missing.pay_missing(database, **WINDOW).carers == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_missing.pay_missing(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "pay-missing", "--from", "2026-01-01", "--to", "2026-01-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "pay-missing", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,visits,minutes"
