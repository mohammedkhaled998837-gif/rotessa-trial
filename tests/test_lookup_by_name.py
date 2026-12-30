"""The desk can name a client or a funder as well as quote its code.

Commands added a client by name and then asked for it by the same name, and every read wanted the
code. A name that matches two people is refused with the codes to choose between, because guessing
is how a note lands on the wrong record.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import parties as party_rules
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))


def test_a_client_is_found_by_its_name(database, seeded):
    client = party_rules.require_client(database, "Ada Mensah")
    assert client.reference == "CLI-0001"


def test_a_client_is_found_by_its_code(database, seeded):
    assert party_rules.require_client(database, "cli-0001").reference == "CLI-0001"


def test_a_funder_is_found_by_its_name(database, seeded):
    assert party_rules.require_funder(database, "City Council").reference == "FUN-001"


def test_a_name_that_matches_two_clients_is_refused_with_the_codes(database, seeded):
    party_store.insert_client(
        database,
        party_store.get_client(database, "cli_1").__class__(
            id="cli_2",
            reference="CLI-0002",
            name="Ada Mensah",
            funder_id="fun_1",
            address_line1="14 Bridge Street",
            city="Leeds",
            postcode="LS1 4AP",
            telephone=None,
            risk_flags="",
            status=ClientStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    with pytest.raises(InputError) as caught:
        party_rules.require_client(database, "Ada Mensah")
    assert caught.value.hint is not None
    assert "CLI-0001" in caught.value.hint
    assert "CLI-0002" in caught.value.hint


def test_the_cli_reads_a_client_by_name(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    body = json_ok(capsys, "client", "show", "Ada Mensah")
    assert body["reference"] == "CLI-0001"


def test_an_unknown_name_still_says_what_to_run(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    status, _, err = run(capsys, "client", "show", "Nobody At All")
    assert status != 0
    assert "client list" in err
