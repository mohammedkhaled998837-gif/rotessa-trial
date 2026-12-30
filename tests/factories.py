"""Shared builders for the rota and billing tests.

Both test modules need a funder, a client, a carer and visits in known states.
Keeping those builders here means a change to the shape of a record is one edit,
not four, and the tests read as statements about behaviour rather than setup.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TypedDict

from rotessa.specs.enums import (
    CarerStatus,
    ClientStatus,
    EmploymentType,
    FunderStatus,
    TrainingCourse,
    VisitState,
)
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import trainings as training_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Client, Funder, Training, Visit


class Window(TypedDict):
    """The two dates every report takes, so ``**WINDOW`` is checked rather than guessed."""

    start: date
    end: date


FUNDER_ID = "fun_1"
CLIENT_ID = "cli_1"
CARER_ID = "car_1"


def seed_desk(
    database: Database, now: datetime, *, cap: int | None = 600, with_carer: bool = True
) -> tuple[Client, Carer | None]:
    """One funder, one client and, unless a test brings its own, one carer."""
    funder = Funder(
        id=FUNDER_ID,
        reference="FUN-001",
        name="City Council",
        hourly_rate_cents=2_400,
        funded_minutes_per_week=cap,
        payment_terms_days=30,
        status=FunderStatus.ACTIVE,
        arrears_limit_cents=0,
        retained_bp=0,
        created_at=now,
        updated_at=now,
    )
    party_store.insert_funder(database, funder)
    client = Client(
        id=CLIENT_ID,
        reference="CLI-0001",
        name="Ada Mensah",
        funder_id=funder.id,
        address_line1="12 Bridge Street",
        city="Leeds",
        postcode="LS1 4AP",
        telephone=None,
        risk_flags="",
        status=ClientStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    party_store.insert_client(database, client)
    if not with_carer:
        return client, None
    carer = Carer(
        id=CARER_ID,
        reference="CAR-001",
        name="Nadia Haddad",
        employment_type=EmploymentType.EMPLOYED,
        contracted_minutes_per_week=900,
        pay_rate_cents=1_500,
        status=CarerStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    carer_store.insert(database, carer)
    carer_store.add_skill(database, carer.id, "moving_and_handling")
    training_store.insert(
        database,
        Training(
            id="trn_seed_handling",
            carer_id=carer.id,
            course=TrainingCourse.MOVING_AND_HANDLING,
            completed_on=now.date() - timedelta(days=30),
            expires_on=None,
            provider="in-house",
            reference="",
            created_at=now,
            created_by="seed",
        ),
    )
    return client, carer


def a_visit_written_before_the_pause_guard(
    database: Database,
    now: datetime,
    *,
    day_on: date,
    client_id: str = CLIENT_ID,
    state: VisitState = VisitState.PLANNED,
) -> Visit:
    """A visit written straight to the table on a day the client's care is paused.

    The writer refuses a visit inside a pause now, so a row like this only exists from before the
    guard. The tests that use it are about what the rota does with one that is already there.
    """
    visit = Visit(
        id=f"vis_legacy_{day_on.isoformat()}_{state.value}",
        client_id=client_id,
        plan_visit_id=None,
        carer_id=None,
        visit_date=day_on,
        window_start_minute=9 * 60,
        window_end_minute=10 * 60,
        duration_minutes=60,
        task="personal care",
        required_skill=None,
        state=state,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=None,
        created_at=now,
        updated_at=now,
    )
    database.execute(
        "INSERT INTO visits (id, client_id, plan_visit_id, carer_id, visit_date, "
        "window_start_minute, window_end_minute, duration_minutes, task, required_skill, state, "
        "started_at, completed_at, minutes_delivered, outcome_note, created_at, updated_at) "
        "VALUES (?, ?, NULL, NULL, ?, ?, ?, ?, ?, NULL, ?, NULL, NULL, NULL, NULL, ?, ?)",
        (
            visit.id,
            visit.client_id,
            visit.visit_date.isoformat(),
            visit.window_start_minute,
            visit.window_end_minute,
            visit.duration_minutes,
            visit.task,
            str(visit.state),
            now.isoformat(),
            now.isoformat(),
        ),
    )
    return visit


def a_visit(
    database: Database,
    now: datetime,
    *,
    day_on: date,
    state: VisitState = VisitState.COMPLETED,
    minutes: int = 60,
    carer_id: str = CARER_ID,
    client_id: str = CLIENT_ID,
) -> Visit:
    """A visit in a known state, with the meter of minutes the state implies."""
    visit = Visit(
        id=f"vis_{day_on.isoformat()}_{minutes}_{state.value}_{client_id}",
        client_id=client_id,
        plan_visit_id=None,
        # A planned visit has nobody on it yet; every other state has a carer.
        carer_id=None if state is VisitState.PLANNED else carer_id,
        visit_date=day_on,
        window_start_minute=9 * 60,
        window_end_minute=10 * 60,
        duration_minutes=60,
        task="personal care",
        required_skill=None,
        state=state,
        started_at=now if state is not VisitState.PLANNED else None,
        completed_at=now if state is VisitState.COMPLETED else None,
        minutes_delivered=minutes if state is VisitState.COMPLETED else None,
        outcome_note="carer sickness" if state is VisitState.MISSED else None,
        created_at=now,
        updated_at=now,
    )
    visit_store.insert(database, visit)
    return visit
