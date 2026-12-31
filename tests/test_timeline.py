"""The one rule about a day that has not happened yet.

Every record is a statement about the past, so every path that records one refuses a date in
the future. The rule is written once in ``domain.timeline``; these tests prove the paths that
take a date all go through it.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incidents as incident_service
from rotessa.domain import medication as med_service
from rotessa.domain import payments as payment_service
from rotessa.domain import refunds as refund_service
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, MedOutcome, MedRoute, MedStatus
from rotessa.store import billing as billing_store
from rotessa.store import medication as med_store
from rotessa.store.database import Database
from tests.factories import CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
TODAY = date(2026, 3, 16)
TOMORROW = TODAY + timedelta(days=1)


def an_invoice(database: Database) -> None:
    """One issued invoice the seeded funder owes money on."""
    billing_store.insert_invoice(
        database,
        billing_store.to_record(
            {
                "id": "inv_one",
                "number": "INV-1",
                "funder_id": FUNDER_ID,
                "period_start": "2026-03-02",
                "period_end": "2026-03-08",
                "state": "issued",
                "issued_on": "2026-03-09",
                "due_on": "2026-04-08",
                "minutes_billed": 60,
                "subtotal_cents": 3000,
                "tax_cents": 0,
                "total_cents": 3000,
                "credited_cents": 0,
                "retained_cents": 0,
                "voided_on": None,
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def a_medicine(database: Database) -> str:
    """One active medicine for the seeded client."""
    med_store.insert_medication(
        database,
        med_store.med_to_record(
            {
                "id": "med_one",
                "client_id": CLIENT_ID,
                "name": "ramipril",
                "dose": "5mg",
                "route": str(MedRoute.ORAL),
                "due_minute": 480,
                "starts_on": "2026-03-01",
                "ends_on": None,
                "instructions": "with breakfast",
                "status": str(MedStatus.ACTIVE),
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )
    return "med_one"


def test_a_dose_cannot_be_recorded_for_tomorrow(database: Database, seeded: None) -> None:
    medicine = a_medicine(database)

    with pytest.raises(InputError) as caught:
        med_service.record(
            database,
            CLOCK,
            medication_id=medicine,
            outcome=MedOutcome.GIVEN,
            actor="carer",
            on=TOMORROW,
        )

    assert "has not happened" in caught.value.message


def test_money_cannot_arrive_tomorrow(database: Database, seeded: None) -> None:
    an_invoice(database)

    with pytest.raises(InputError) as caught:
        payment_service.record_payment(
            database,
            CLOCK,
            number="INV-1",
            amount_cents=1000,
            actor="manager",
            received_on=TOMORROW,
        )

    assert "cannot be received on a day that has not happened" in caught.value.message


def test_an_incident_cannot_be_dated_tomorrow(database: Database, seeded: None) -> None:
    with pytest.raises(InputError) as caught:
        incident_service.report(
            database,
            CLOCK,
            client_id=CLIENT_ID,
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.LOW,
            summary="slipped in the bathroom",
            occurred_on=TOMORROW,
            actor="manager",
        )

    assert "cannot be dated in the future" in caught.value.message


def test_a_refund_cannot_be_dated_tomorrow(database: Database, seeded: None) -> None:
    an_invoice(database)
    payment_service.record_payment(
        database, CLOCK, number="INV-1", amount_cents=1000, actor="manager", received_on=TODAY
    )

    with pytest.raises(InputError) as caught:
        refund_service.refund(
            database,
            CLOCK,
            number="INV-1",
            amount_cents=500,
            reason="overpaid",
            actor="manager",
            refunded_on=TOMORROW,
        )

    assert "cannot be dated in the future" in caught.value.message


def test_a_payment_received_today_is_recorded(database: Database, seeded: None) -> None:
    an_invoice(database)

    invoice = payment_service.record_payment(
        database, CLOCK, number="INV-1", amount_cents=1000, actor="manager", received_on=TODAY
    )

    assert invoice.number == "INV-1"
