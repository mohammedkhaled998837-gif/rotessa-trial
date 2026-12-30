"""Refuge plans that do not say how to get out."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import peep_no_exits
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database
from rotessa.store.records import Peep
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(database: Database, *, exits: str, key_access: str = "key safe by the porch") -> None:
    """The refuge plan a client has now, with or without a way out."""
    peep_store.replace(
        database,
        Peep(
            id="pep_1",
            client_id=CLIENT_ID,
            exits=exits,
            key_access=key_access,
            lives_alone=True,
            contact_name="Sarah, next door",
            contact_phone="07700 900123",
            mobility_needs="walks with a frame",
            reviewed_on=date(2026, 1, 4),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_plan_with_no_exits_is_listed(database: Database, seeded: None) -> None:
    a_plan(database, exits="  ")

    report = peep_no_exits.peep_no_exits(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].lives_alone is True
    assert report.rows[0].has_key_access is True
    assert report.plans == 1


def test_a_plan_with_exits_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, exits="front door, then left past the bins")

    assert peep_no_exits.peep_no_exits(database).rows == ()


def test_a_plan_with_no_key_access_is_still_listed(database: Database, seeded: None) -> None:
    a_plan(database, exits="", key_access="")

    report = peep_no_exits.peep_no_exits(database)

    assert report.without_exits == 1
    assert report.rows[0].has_key_access is False


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "peep-no-exits"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "peep-no-exits", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,reviewed_on,lives_alone,has_key_access"
    )
