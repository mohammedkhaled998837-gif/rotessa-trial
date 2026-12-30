"""Closing a funder contract: what it refuses, and what it still allows.

Closing is the point where an agency can accidentally strand care that nobody
pays for, so the guard is on the close rather than on the invoice: a final
invoice for care already delivered is exactly what a contract that ended looks
like, and refusing it would lose money instead of protecting it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, status
from rotessa.errors import RuleError
from rotessa.specs.enums import ClientStatus, FunderStatus
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from tests.factories import FUNDER_ID, a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_a_contract_with_an_active_client_cannot_be_closed(desk: Database) -> None:
    with pytest.raises(RuleError) as caught:
        status.set_funder_status(
            desk,
            CLOCK,
            funder_id=FUNDER_ID,
            status=FunderStatus.CLOSED,
            actor="manager",
            reason="contract ended",
        )

    assert "still has active clients" in str(caught.value)


def test_a_contract_can_be_closed_once_its_clients_are_closed(desk: Database) -> None:
    status.set_client_status(
        desk,
        CLOCK,
        client_id="cli_1",
        status=ClientStatus.CLOSED,
        actor="manager",
        reason="care ended",
    )

    closed = status.set_funder_status(
        desk,
        CLOCK,
        funder_id=FUNDER_ID,
        status=FunderStatus.CLOSED,
        actor="manager",
        reason="contract ended",
    )

    assert closed.status is FunderStatus.CLOSED


def test_a_waiting_draft_invoice_stops_the_close(desk: Database) -> None:
    status.set_client_status(
        desk,
        CLOCK,
        client_id="cli_1",
        status=ClientStatus.CLOSED,
        actor="manager",
        reason="care ended",
    )
    a_visit(desk, CLOCK.now(), day_on=MONDAY)
    draft = billing.build_invoice(
        desk,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )

    with pytest.raises(RuleError) as caught:
        status.set_funder_status(
            desk,
            CLOCK,
            funder_id=FUNDER_ID,
            status=FunderStatus.CLOSED,
            actor="manager",
            reason="contract ended",
        )

    assert caught.value.hint is not None
    assert draft.number in caught.value.hint


def test_a_closed_contract_takes_a_final_invoice(desk: Database) -> None:
    a_visit(desk, CLOCK.now(), day_on=MONDAY)
    status.set_client_status(
        desk,
        CLOCK,
        client_id="cli_1",
        status=ClientStatus.CLOSED,
        actor="manager",
        reason="care ended",
    )
    status.set_funder_status(
        desk,
        CLOCK,
        funder_id=FUNDER_ID,
        status=FunderStatus.CLOSED,
        actor="manager",
        reason="contract ended",
    )

    invoice = billing.build_invoice(
        desk,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )

    assert invoice.total_cents > 0


def test_a_closed_contract_can_be_reopened(desk: Database) -> None:
    status.set_client_status(
        desk,
        CLOCK,
        client_id="cli_1",
        status=ClientStatus.CLOSED,
        actor="manager",
        reason="care ended",
    )
    status.set_funder_status(
        desk,
        CLOCK,
        funder_id=FUNDER_ID,
        status=FunderStatus.CLOSED,
        actor="manager",
        reason="contract ended",
    )

    reopened = status.set_funder_status(
        desk, CLOCK, funder_id=FUNDER_ID, status=FunderStatus.ACTIVE, actor="manager"
    )

    assert reopened.status is FunderStatus.ACTIVE
    assert party_store.get_funder(desk, FUNDER_ID).status is FunderStatus.ACTIVE
