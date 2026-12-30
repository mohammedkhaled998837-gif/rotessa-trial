"""Risk assessments: dated, reviewed, and one of them changes the rota."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import coverage
from rotessa.domain import risks as risk_service
from rotessa.errors import DuplicateError, InputError
from rotessa.specs.enums import RiskKind, RiskLevel, VisitState
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def assess(database: Database, **kwargs: object) -> object:
    fields: dict[str, object] = {
        "client_id": "cli_1",
        "kind": RiskKind.FALLS,
        "level": RiskLevel.MEDIUM,
        "assessment": "unsteady on the stairs; stay beside her going down",
        "assessed_on": date(2026, 1, 5),
        "actor": "manager",
    }
    fields.update(kwargs)
    return risk_service.assess(database, CLOCK, **fields)  # type: ignore[arg-type]


def test_an_assessment_is_recorded_with_its_review_date(desk: Database) -> None:
    risk = assess(desk, review_due_on=date(2026, 7, 5))

    assert risk.review_due_on == date(2026, 7, 5)  # type: ignore[attr-defined]
    assert risk_service.current(desk, "cli_1")[RiskKind.FALLS].level is RiskLevel.MEDIUM


def test_the_review_date_defaults_to_a_year(desk: Database) -> None:
    risk = assess(desk)

    assert risk.review_due_on == date(2027, 1, 5)  # type: ignore[attr-defined]


def test_an_assessment_without_a_sentence_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        assess(desk, assessment="   ")

    assert "needs a sentence" in str(caught.value)


def test_a_future_assessment_date_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        assess(desk, assessed_on=MONDAY + timedelta(days=1))

    assert "future" in str(caught.value)


def test_a_review_date_before_the_assessment_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        assess(desk, review_due_on=date(2025, 12, 1))

    assert "on or before" in str(caught.value)


def test_the_same_assessment_cannot_be_recorded_twice(desk: Database) -> None:
    assess(desk)

    with pytest.raises(DuplicateError) as caught:
        assess(desk)

    assert "already has" in str(caught.value)


def test_a_review_keeps_the_assessment_it_replaces(desk: Database) -> None:
    assess(desk, assessed_on=date(2025, 1, 5))
    assess(desk, assessed_on=date(2026, 1, 5), level=RiskLevel.HIGH)

    held = risk_service.current(desk, "cli_1")

    assert held[RiskKind.FALLS].assessed_on == date(2026, 1, 5)
    assert held[RiskKind.FALLS].level is RiskLevel.HIGH


def test_a_high_handling_risk_makes_the_skill_mandatory(desk: Database) -> None:
    assess(
        desk,
        kind=RiskKind.MOVING_AND_HANDLING,
        level=RiskLevel.HIGH,
        assessment="needs two carers and a hoist; never lift alone",
    )

    assert risk_service.required_skill(desk, "cli_1") == "moving_and_handling"


def test_a_medium_handling_risk_does_not_change_the_rota(desk: Database) -> None:
    assess(desk, kind=RiskKind.MOVING_AND_HANDLING, level=RiskLevel.MEDIUM)

    assert risk_service.required_skill(desk, "cli_1") is None


def test_the_handling_risk_refuses_a_carer_without_the_skill(desk: Database) -> None:
    from rotessa.specs.enums import CarerStatus, EmploymentType
    from rotessa.store import carers as carer_store
    from rotessa.store.records import Carer

    carer_store.insert(
        desk,
        Carer(
            id="car_2",
            reference="CAR-002",
            name="Tom Fairbairn",
            employment_type=EmploymentType.BANK,
            contracted_minutes_per_week=900,
            pay_rate_cents=1_500,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    assess(
        desk,
        kind=RiskKind.MOVING_AND_HANDLING,
        level=RiskLevel.HIGH,
        assessment="needs a hoist; trained carers only",
    )
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    available, refused = coverage.candidates(desk, visit)

    assert [candidate.carer.reference for candidate in available] == ["CAR-001"]
    assert [(row.carer_reference, row.reason) for row in refused] == [
        ("CAR-002", "lacks the skill moving_and_handling")
    ]


def test_reviews_due_lists_the_current_assessment_once_its_date_passes(desk: Database) -> None:
    assess(desk, review_due_on=date(2026, 3, 1))

    rows = risk_service.reviews_due(desk, as_of=MONDAY)

    assert [row.kind for row in rows] == [RiskKind.FALLS]
    assert risk_service.reviews_due(desk, as_of=date(2026, 2, 1)) == []
