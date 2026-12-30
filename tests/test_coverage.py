"""The rota rules: skills, leave, double booking and contracted hours."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import compliance, cover, coverage
from rotessa.domain import training as training_service
from rotessa.domain.roster import generate
from rotessa.errors import ConflictError, InputError, RuleError
from rotessa.ids import new_id
from rotessa.specs.enums import (
    CarerStatus,
    EmploymentType,
    PlanState,
    TrainingCourse,
    VisitState,
)
from rotessa.store import carers as carer_store
from rotessa.store import plans as plan_store
from rotessa.store import trainings as training_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, Carer, Client, PlanVisit, Training, Visit
from tests.factories import seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 2, 7, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def seed(database: Database) -> tuple[Client, CarePlan]:
    """The standard desk plus an active plan with one weekly morning visit."""
    # These tests build their own carers, so the desk brings none.
    client, _ = seed_desk(database, CLOCK.now(), with_carer=False)
    plan = CarePlan(
        id="pln_1",
        client_id=client.id,
        version=1,
        state=PlanState.ACTIVE,
        starts_on=MONDAY,
        ends_on=None,
        review_due_on=MONDAY + timedelta(days=90),
        created_at=CLOCK.now(),
        created_by="manager",
    )
    plan_store.insert_plan(database, plan)
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id="plv_1",
            care_plan_id=plan.id,
            weekday=0,
            window_start_minute=9 * 60,
            window_end_minute=11 * 60,
            duration_minutes=60,
            required_skill="moving_and_handling",
            task="morning personal care",
        ),
    )
    return client, plan


def a_carer(
    database: Database, *, reference: str, minutes: int = 600, skills: tuple[str, ...] = ()
) -> Carer:
    now = CLOCK.now()
    carer = Carer(
        id=f"car_{reference}",
        reference=reference,
        name=f"Carer {reference}",
        employment_type=EmploymentType.EMPLOYED,
        contracted_minutes_per_week=minutes,
        pay_rate_cents=1_500,
        status=CarerStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    carer_store.insert(database, carer)
    for skill in skills:
        carer_store.add_skill(database, carer.id, skill)
        course = training_service.SKILL_COURSES.get(skill)
        if course is None:
            continue
        # A skill is only worth holding if the course behind it is on record.
        training_store.insert(
            database,
            Training(
                id=f"trn_{reference}_{skill}",
                carer_id=carer.id,
                course=course,
                completed_on=MONDAY - timedelta(days=30),
                expires_on=None,
                provider="in-house",
                reference="",
                created_at=now,
                created_by="seed",
            ),
        )
    return carer


def a_visit(database: Database, *, start: int = 540, end: int = 600, minutes: int = 60) -> Visit:
    now = CLOCK.now()
    visit = Visit(
        id=new_id("vis", instant=now),
        client_id="cli_1",
        plan_visit_id=None,
        carer_id=None,
        visit_date=MONDAY,
        window_start_minute=start,
        window_end_minute=end,
        duration_minutes=minutes,
        task="morning personal care",
        required_skill="moving_and_handling",
        state=VisitState.PLANNED,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=None,
        created_at=now,
        updated_at=now,
    )
    visit_store.insert(database, visit)
    return visit


def test_generate_creates_one_visit_per_matching_weekday(database: Database) -> None:
    seed(database)
    result = generate(
        database,
        CLOCK,
        client_reference="CLI-0001",
        start=MONDAY,
        end=MONDAY + timedelta(days=13),
        actor="manager",
    )
    assert result.created_count == 2
    assert all(visit.visit_date.weekday() == 0 for visit in result.created)


def test_generate_is_idempotent(database: Database) -> None:
    seed(database)
    first = generate(
        database, CLOCK, client_reference="CLI-0001", start=MONDAY, end=MONDAY, actor="manager"
    )
    second = generate(
        database, CLOCK, client_reference="CLI-0001", start=MONDAY, end=MONDAY, actor="manager"
    )
    assert first.created_count == 1
    assert second.created_count == 0
    assert second.already_present == 1


def test_generate_stops_at_the_plan_end(database: Database) -> None:
    _client, plan = seed(database)
    plan_store.set_plan_state(database, plan.id, PlanState.ENDED)
    with pytest.raises(RuleError):
        generate(database, CLOCK, client_reference="CLI-0001", start=MONDAY, end=MONDAY, actor="m")


def test_a_carer_without_the_skill_is_refused(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", skills=())
    visit = a_visit(database)
    available, refused = coverage.candidates(database, visit)
    assert available == []
    assert "lacks the skill" in refused[0].reason


def test_an_overlapping_visit_blocks_the_carer(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    first = a_visit(database)
    coverage.assign(database, CLOCK, visit_id=first.id, carer_reference=carer.reference, actor="m")
    second = a_visit(database, start=570, end=630)
    with pytest.raises(ConflictError):
        coverage.assign(
            database, CLOCK, visit_id=second.id, carer_reference=carer.reference, actor="m"
        )


def test_a_back_to_back_visit_is_refused_for_travel(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    first = a_visit(database)
    coverage.assign(database, CLOCK, visit_id=first.id, carer_reference=carer.reference, actor="m")
    second = a_visit(database, start=600, end=660)
    with pytest.raises(ConflictError) as caught:
        coverage.assign(
            database, CLOCK, visit_id=second.id, carer_reference=carer.reference, actor="m"
        )
    assert "travel" in caught.value.message


def test_a_visit_after_the_travel_gap_is_allowed(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    first = a_visit(database)
    coverage.assign(database, CLOCK, visit_id=first.id, carer_reference=carer.reference, actor="m")
    second = a_visit(database, start=615, end=675)
    assigned = coverage.assign(
        database, CLOCK, visit_id=second.id, carer_reference=carer.reference, actor="m"
    )
    assert assigned.carer_id == carer.id


def test_contracted_hours_are_enforced(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", minutes=90, skills=("moving_and_handling",))
    first = a_visit(database)
    coverage.assign(database, CLOCK, visit_id=first.id, carer_reference=carer.reference, actor="m")
    second = a_visit(database, start=660, end=720)
    with pytest.raises(RuleError) as caught:
        coverage.assign(
            database, CLOCK, visit_id=second.id, carer_reference=carer.reference, actor="m"
        )
    assert "contracted hours" in caught.value.message


def test_leave_blocks_the_carer(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    carer_store.add_unavailability(
        database,
        entry_id="una_1",
        carer_id=carer.id,
        starts_on=MONDAY,
        ends_on=MONDAY,
        reason="annual leave",
    )
    visit = a_visit(database)
    with pytest.raises(ConflictError) as caught:
        coverage.assign(
            database, CLOCK, visit_id=visit.id, carer_reference=carer.reference, actor="m"
        )
    assert "annual leave" in (caught.value.hint or "")


def test_cover_places_the_hardest_visit_first(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", skills=("moving_and_handling",), minutes=600)
    a_carer(database, reference="CAR-002", skills=(), minutes=600)
    a_visit(database)
    result = cover.cover(database, CLOCK, start=MONDAY, end=MONDAY, actor="manager")
    assert len(result.assigned) == 1
    assert result.uncovered == ()


def test_cover_reports_what_it_could_not_place(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", skills=(), minutes=600)
    a_visit(database)
    result = cover.cover(database, CLOCK, start=MONDAY, end=MONDAY, actor="manager")
    assert result.assigned == ()
    assert result.uncovered[0][2] == "lacks the skill moving_and_handling"


def test_a_proposal_names_a_carer_and_writes_nothing(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    a_visit(database)
    proposals = cover.propose(database, start=MONDAY, end=MONDAY)
    assert len(proposals) == 1
    assert proposals[0].carer_reference == "CAR-001"
    assert proposals[0].reason == ""
    # nothing was assigned: the visit is still waiting
    assert len(visit_store.unassigned_between(database, start=MONDAY, end=MONDAY)) == 1


def test_a_proposal_strands_a_visit_its_carer_cannot_reach(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", minutes=60, skills=("moving_and_handling",))
    a_visit(database)
    a_visit(database, start=660, end=720)
    proposals = cover.propose(database, start=MONDAY, end=MONDAY)
    assert len(proposals) == 2
    placed = [row for row in proposals if row.carer_reference]
    stranded = [row for row in proposals if row.carer_reference is None]
    assert len(placed) == 1
    assert len(stranded) == 1
    assert stranded[0].reason


def test_a_proposal_refuses_a_backwards_window(database: Database) -> None:
    seed(database)
    with pytest.raises(InputError):
        cover.propose(database, start=MONDAY, end=MONDAY - timedelta(days=1))


def test_alternatives_say_who_can_take_a_visit_and_who_cannot(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    a_carer(database, reference="CAR-002")
    visit = a_visit(database)
    rows = cover.alternatives(database, visit)
    verdicts = {row.carer_reference: (row.can_take, row.reason) for row in rows}
    assert verdicts["CAR-001"][0] is True
    assert verdicts["CAR-002"][0] is False
    assert "skill" in verdicts["CAR-002"][1]


def test_a_carer_whose_certificate_lapsed_cannot_take_the_visit(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    database.execute("DELETE FROM trainings WHERE carer_id = ?", (carer.id,))
    training_store.insert(
        database,
        Training(
            id="trn_lapsed",
            carer_id=carer.id,
            course=TrainingCourse.MOVING_AND_HANDLING,
            completed_on=MONDAY - timedelta(days=400),
            expires_on=MONDAY - timedelta(days=5),
            provider="in-house",
            reference="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )
    visit = a_visit(database)

    available, refused = coverage.candidates(database, visit)

    assert available == []
    assert refused[0].reason == "the moving_and_handling certificate lapsed on 2026-02-25"
    with pytest.raises(RuleError) as caught:
        coverage.assign(
            database, CLOCK, visit_id=visit.id, carer_reference="CAR-001", actor="manager"
        )
    assert "moving_and_handling certificate lapsed on 2026-02-25" in str(caught.value)


def test_a_carer_with_no_course_on_record_cannot_take_the_visit(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    database.execute("DELETE FROM trainings WHERE carer_id = ?", (carer.id,))
    # The skill is on the record but nothing evidences it.
    training_store.insert(
        database,
        Training(
            id="trn_other",
            carer_id=carer.id,
            course=TrainingCourse.SAFEGUARDING,
            completed_on=MONDAY - timedelta(days=10),
            expires_on=None,
            provider="in-house",
            reference="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )
    visit = a_visit(database)

    with pytest.raises(RuleError) as caught:
        coverage.assign(
            database, CLOCK, visit_id=visit.id, carer_reference="CAR-001", actor="manager"
        )

    assert "the moving_and_handling course is not on record" in str(caught.value)


def test_a_shortfall_gives_one_reason_per_visit(database: Database) -> None:
    seed(database)
    a_carer(database, reference="CAR-001", skills=())
    a_carer(database, reference="CAR-002", skills=())
    a_visit(database)

    rows = coverage.shortfalls(database, start=MONDAY, end=MONDAY)

    assert len(rows) == 1
    shortfall = rows[0]
    assert shortfall.cause == "skill"
    assert shortfall.reason == "2 of 2 carers: lacks the skill moving_and_handling"
    assert shortfall.refused_carers == 2


def test_a_certificate_shortfall_is_reported_as_training(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    database.execute("DELETE FROM trainings WHERE carer_id = ?", (carer.id,))
    a_visit(database)

    rows = coverage.shortfalls(database, start=MONDAY, end=MONDAY)

    assert rows[0].cause == "training"
    assert "course is not on record" in rows[0].reason


def test_the_compliance_page_counts_visits_a_certificate_kept_off(database: Database) -> None:
    seed(database)
    carer = a_carer(database, reference="CAR-001", skills=("moving_and_handling",))
    database.execute("DELETE FROM trainings WHERE carer_id = ?", (carer.id,))
    a_visit(database)

    summary = compliance.summarise(database, start=MONDAY, end=MONDAY)

    assert summary.visits_blocked_by_training == 1
    assert summary.visits_covered == 0
