"""Refuge plans with nobody to ring."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import peep_no_contact
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database
from rotessa.store.records import Peep
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(database: Database, *, name: str, phone: str) -> None:
    """The refuge plan a client has now, with or without somebody to ring."""
    peep_store.replace(
        database,
        Peep(
            id="pep_1",
            client_id=CLIENT_ID,
            exits="front door, then left",
            key_access="key safe by the porch",
            lives_alone=True,
            contact_name=name,
            contact_phone=phone,
            mobility_needs="walks with a frame",
            reviewed_on=date(2026, 1, 4),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_plan_with_no_contact_is_listed(database: Database, seeded: None) -> None:
    a_plan(database, name="", phone="")

    report = peep_no_contact.peep_no_contact(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].has_name is False
    assert report.no_number == 1
    assert report.plans == 1


def test_a_plan_with_a_name_and_a_number_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, name="Sarah, next door", phone="07700 900123")

    assert peep_no_contact.peep_no_contact(database).rows == ()


def test_a_plan_with_a_number_and_no_name_is_still_listed(database: Database, seeded: None) -> None:
    a_plan(database, name="  ", phone="07700 900123")

    report = peep_no_contact.peep_no_contact(database)

    assert report.without_contact == 1
    assert report.no_number == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "peep-no-contact"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "peep-no-contact", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,reviewed_on,has_name,has_phone"
