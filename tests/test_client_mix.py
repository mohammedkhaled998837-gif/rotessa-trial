"""How the client base splits across contracts: the clients, and the care they carry.

A contract's size is a pricing question, so the tests pin the clients counted on it, the
care their plans ask for, and the client who is on no contract at all.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_mix
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))


def test_a_contract_carries_its_clients_and_their_plans(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(capsys, "report", "client-mix")

    assert payload[0]["funder"] == "FUN-001"
    assert payload[0]["clients"] == 1
    assert payload[0]["planned_minutes_per_week"] == 60


def test_a_client_with_no_plan_still_counts_as_a_client(database: Database, seeded: None) -> None:
    rows = client_mix.client_mix(database)

    assert [(row.funder_reference, row.clients, row.planned_minutes_per_week) for row in rows] == [
        ("FUN-001", 1, 0)
    ]


def test_a_closed_client_is_not_on_the_contract(database: Database, seeded: None) -> None:
    party_store.update_client(database, CLIENT_ID, {"status": str(ClientStatus.CLOSED)})

    rows = client_mix.client_mix(database)

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-mix", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "funder,clients,planned_minutes_per_week,minutes_per_client"
    assert out.splitlines()[1] == "FUN-001,1,60,60"


def test_the_table_says_how_many_contracts_carry_the_clients(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-mix")

    assert status == 0
    assert "1 clients across 1 contracts" in out
