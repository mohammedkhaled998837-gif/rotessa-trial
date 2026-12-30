"""Where the clients are: the district, the clients, and the care each area carries.

A rota is built on a map, so the tests pin the outward part of the postcode as the area, the
client with no postcode kept in its own row, and the care each area's plans ask for.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_density
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))


def test_the_district_is_the_outward_part_of_the_postcode() -> None:
    assert client_density.district("LS1 4AP") == "LS1"
    assert client_density.district(" ls2 9jt ") == "LS2"


def test_a_client_with_no_postcode_keeps_its_own_row(database: Database, seeded: None) -> None:
    party_store.update_client(database, CLIENT_ID, {"postcode": None})

    rows = client_density.client_density(database)

    assert [(row.area, row.clients) for row in rows] == [("no postcode", 1)]


def test_the_care_of_an_area_is_the_plans_it_asks_for(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(capsys, "report", "client-density")

    # The seeded client was added without a postcode, which is a row of its own.
    assert payload[0]["area"] == "no postcode"
    assert payload[0]["clients"] == 1
    assert payload[0]["planned_minutes_per_week"] == 60


def test_a_client_with_a_postcode_is_counted_under_its_district(
    database: Database, seeded: None
) -> None:
    party_store.update_client(database, CLIENT_ID, {"postcode": "LS1 4AP"})

    rows = client_density.client_density(database)

    assert [(row.area, row.clients) for row in rows] == [("LS1", 1)]


def test_an_inactive_client_is_not_density(database: Database, seeded: None) -> None:
    party_store.update_client(database, CLIENT_ID, {"status": str(ClientStatus.CLOSED)})

    rows = client_density.client_density(database)

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-density", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "area,clients,planned_minutes_per_week,minutes_per_client"
    assert out.splitlines()[1] == "no postcode,1,60,60"


def test_the_table_says_how_many_clients_and_areas(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-density")

    assert status == 0
    assert "1 clients in 1 areas" in out
