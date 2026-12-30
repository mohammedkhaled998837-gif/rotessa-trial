"""Ending or suspending a party's care needs a reason, on every path that does it.

Voiding an invoice, writing off a debt, refunding money, pausing care, cancelling a visit and
ending an absence all refuse without a reason, because somebody asks why months later. Closing a
client or a contract is the same event, so it refuses the same way, from the one writer both
statuses go through.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import status
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus, FunderStatus
from rotessa.store.database import Database
from tests.factories import CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))


def test_closing_a_client_without_a_reason_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError) as caught:
        status.set_client_status(
            database, CLOCK, client_id=CLIENT_ID, status=ClientStatus.CLOSED, actor="manager"
        )

    assert "needs a reason" in caught.value.message
    assert "--reason" in (caught.value.hint or "")


def test_suspending_a_client_without_a_reason_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        status.set_client_status(
            database, CLOCK, client_id=CLIENT_ID, status=ClientStatus.SUSPENDED, actor="manager"
        )


def test_reactivating_a_client_needs_no_reason(database: Database, seeded: None) -> None:
    status.set_client_status(
        database,
        CLOCK,
        client_id=CLIENT_ID,
        status=ClientStatus.SUSPENDED,
        actor="manager",
        reason="hospital",
    )

    reopened = status.set_client_status(
        database, CLOCK, client_id=CLIENT_ID, status=ClientStatus.ACTIVE, actor="manager"
    )

    assert reopened.status is ClientStatus.ACTIVE


def test_closing_a_funder_without_a_reason_is_refused(database: Database, seeded: None) -> None:
    status.set_client_status(
        database,
        CLOCK,
        client_id=CLIENT_ID,
        status=ClientStatus.CLOSED,
        actor="manager",
        reason="care ended",
    )

    with pytest.raises(InputError) as caught:
        status.set_funder_status(
            database, CLOCK, funder_id=FUNDER_ID, status=FunderStatus.CLOSED, actor="manager"
        )

    assert "needs a reason" in caught.value.message


def test_the_reason_is_written_into_the_journal(database: Database, seeded: None) -> None:
    status.set_client_status(
        database,
        CLOCK,
        client_id=CLIENT_ID,
        status=ClientStatus.CLOSED,
        actor="manager",
        reason="moved into residential care",
    )

    row = database.query_one(
        "SELECT detail_json FROM audit_log WHERE action = 'client.status' ORDER BY id DESC LIMIT 1"
    )
    assert row is not None
    assert "moved into residential care" in str(row["detail_json"])
