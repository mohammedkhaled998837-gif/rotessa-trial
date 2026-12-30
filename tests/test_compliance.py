"""The compliance summary: one page, from figures other modules already own."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import compliance
from rotessa.domain import medication as med_service
from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome, MedRoute, VisitState
from rotessa.store.database import Database
from tests.factories import a_visit

SEED_CAP = None

CLOCK = FrozenClock(datetime(2026, 3, 16, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_an_empty_period_reports_everything_complete(database: Database, seeded: None) -> None:
    summary = compliance.summarise(database, start=MONDAY, end=MONDAY + timedelta(days=6))
    assert summary.visits_scheduled == 0
    assert summary.cover_bp == 10_000
    assert summary.medication_bp == 10_000
    assert summary.missed_reasons == ()


def test_the_summary_counts_what_happened(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED, minutes=60)
    a_visit(
        database,
        CLOCK.now(),
        day_on=MONDAY + timedelta(days=1),
        state=VisitState.MISSED,
        minutes=45,
    )
    summary = compliance.summarise(database, start=MONDAY, end=MONDAY + timedelta(days=6))
    assert summary.visits_scheduled == 2
    assert summary.visits_completed == 1
    assert summary.visits_missed == 1
    assert summary.completion_bp == 5_000
    assert summary.missed_reasons


def test_a_medication_gap_reaches_the_summary(database: Database, seeded: None) -> None:
    medication = med_service.prescribe(
        database,
        CLOCK,
        client_id="cli_1",
        name="Metformin",
        dose="500mg",
        route=MedRoute.ORAL,
        due_minute=8 * 60,
        starts_on=MONDAY,
        actor="nurse",
    )
    med_service.record(
        database,
        CLOCK,
        medication_id=medication.id,
        outcome=MedOutcome.GIVEN,
        on=MONDAY,
        actor="carer",
    )
    summary = compliance.summarise(database, start=MONDAY, end=MONDAY + timedelta(days=1))
    assert summary.doses_due == 2
    assert summary.doses_answered == 1
    assert summary.medication_bp == 5_000


def test_an_overdue_review_is_counted_at_the_end_of_the_period(
    database: Database, seeded: None
) -> None:
    from rotessa.domain import plans

    plans.create_plan(
        database,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        review_due_on=MONDAY + timedelta(days=7),
        actor="coordinator",
    )
    summary = compliance.summarise(database, start=MONDAY, end=MONDAY + timedelta(days=14))
    assert summary.reviews_overdue == 1


def test_a_backwards_period_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        compliance.summarise(database, start=MONDAY + timedelta(days=7), end=MONDAY)


def test_weeks_covered_counts_each_rota_week_once() -> None:
    assert compliance.weeks_covered(MONDAY, MONDAY) == 1
    assert compliance.weeks_covered(MONDAY, MONDAY + timedelta(days=7)) == 2
    # 20 days on from Monday 2 March lands in the week starting 16 March
    assert compliance.weeks_covered(MONDAY, MONDAY + timedelta(days=20)) == 3
