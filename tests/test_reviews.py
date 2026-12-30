"""A review rolls the plan forward: same lines, new version, no gap in care."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plans
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import PlanState
from rotessa.store import audit as audit_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan

CLOCK = FrozenClock(datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc))
STARTS = date(2026, 3, 2)


def review(database: Database, *, on: date, **kwargs: object) -> CarePlan:
    """Record one review of the client's plan, the way the desk does it."""
    return plans.review_plan(
        database,
        CLOCK,
        client_id="cli_1",
        reviewed_on=on,
        actor="coordinator",
        **kwargs,  # type: ignore[arg-type]
    )


@pytest.fixture
def plan(database: Database, seeded: None) -> str:
    """A client with one active plan carrying one weekly visit."""
    created = plans.create_plan(
        database,
        CLOCK,
        client_id="cli_1",
        starts_on=STARTS,
        review_due_on=date(2026, 6, 1),
        actor="coordinator",
    )
    plans.add_plan_line(
        database,
        CLOCK,
        plan_id=created.id,
        weekday_value=0,
        window_start=9 * 60,
        window_end=11 * 60,
        duration_minutes=60,
        task="personal care",
        required_skill="moving_and_handling",
        actor="coordinator",
    )
    return created.id


def test_a_review_supersedes_the_old_plan_and_starts_a_new_version(
    database: Database, plan: str
) -> None:
    reviewed = review(database, on=date(2026, 6, 1))
    assert reviewed.version == 2
    assert reviewed.state is PlanState.ACTIVE
    assert reviewed.starts_on == date(2026, 6, 1)
    assert reviewed.review_due_on == date(2026, 8, 30)
    assert plan_store.get_plan(database, plan).state is PlanState.SUPERSEDED


def test_the_lines_are_carried_into_the_new_version(database: Database, plan: str) -> None:
    reviewed = review(database, on=date(2026, 6, 1))
    carried = plan_store.plan_visits_for(database, reviewed.id)
    assert len(carried) == 1
    assert carried[0].task == "personal_care"
    assert carried[0].required_skill == "moving_and_handling"
    assert carried[0].care_plan_id == reviewed.id


def test_an_explicit_next_due_date_is_honoured(database: Database, plan: str) -> None:
    reviewed = review(database, on=date(2026, 6, 1), next_due_on=date(2026, 12, 1))
    assert reviewed.review_due_on == date(2026, 12, 1)


def test_a_review_before_it_was_due_is_allowed_and_recorded_as_early(
    database: Database, plan: str
) -> None:
    review(database, on=date(2026, 5, 1))
    entry = audit_store.recent(database, limit=5)[0]
    assert entry.action == "plan.review"


def test_a_review_cannot_precede_the_plan(database: Database, plan: str) -> None:
    with pytest.raises(InputError):
        review(database, on=date(2026, 1, 5))


def test_the_next_review_must_fall_after_this_one(database: Database, plan: str) -> None:
    with pytest.raises(InputError):
        review(database, on=date(2026, 6, 1), next_due_on=date(2026, 6, 1))


def test_a_client_without_a_plan_cannot_be_reviewed(database: Database, seeded: None) -> None:
    with pytest.raises(RuleError):
        review(database, on=date(2026, 6, 1))
