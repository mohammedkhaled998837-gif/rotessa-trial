"""What the care of each client costs in pay.

The cost is the minutes each carer delivered at that carer's own rate, so two clients with
the same hours can cost different money.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_cost
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, ClientStatus, EmploymentType, VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Client, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_bank_carer(database: Database) -> str:
    """A carer on the bank rate, which is the dearer hour."""
    carer_store.insert(
        database,
        Carer(
            id="car_bank",
            reference="CAR-0002",
            name="Rosa Pike",
            employment_type=EmploymentType.BANK,
            contracted_minutes_per_week=0,
            pay_rate_cents=1_800,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "car_bank"


def another_client(database: Database) -> str:
    """A second client on the same funder."""
    client_store.insert_client(
        database,
        Client(
            id="cli_2",
            reference="CLI-0002",
            name="Sam Okafor",
            funder_id=FUNDER_ID,
            address_line1="9 Mill Lane",
            city="Leeds",
            postcode="LS2 8QT",
            telephone=None,
            risk_flags="",
            status=ClientStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "cli_2"


def a_delivered_visit(
    database: Database, *, client_id: str, carer_id: str, minutes: int, day_on: date
) -> None:
    """A completed visit with the minutes that were delivered."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{client_id}_{carer_id}_{day_on.isoformat()}",
            client_id=client_id,
            plan_visit_id=None,
            carer_id=carer_id,
            visit_date=day_on,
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


def test_the_cost_is_the_minutes_at_the_carers_rate(database: Database, seeded: None) -> None:
    a_delivered_visit(
        database, client_id=CLIENT_ID, carer_id=CARER_ID, minutes=120, day_on=date(2026, 3, 2)
    )

    report = client_cost.client_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.minutes, row.cost_cents) == (120, 3_000)
    assert row.cost_per_hour_cents == 1_500


def test_a_dearer_carer_makes_the_same_hours_cost_more(database: Database, seeded: None) -> None:
    bank = a_bank_carer(database)
    other = another_client(database)
    a_delivered_visit(
        database, client_id=CLIENT_ID, carer_id=CARER_ID, minutes=60, day_on=date(2026, 3, 2)
    )
    a_delivered_visit(database, client_id=other, carer_id=bank, minutes=60, day_on=date(2026, 3, 3))

    report = client_cost.client_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.client_reference for row in report.clients] == ["CLI-0002", "CLI-0001"]
    assert report.clients[0].cost_cents == 1_800
    assert report.cost_cents == 3_300


def test_a_visit_nobody_delivered_is_not_counted(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), state=VisitState.MISSED)

    report = client_cost.client_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.clients == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_cost.client_cost(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-cost", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,name,minutes,cost_cents,cost_per_hour_cents"]
