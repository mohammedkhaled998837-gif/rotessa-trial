"""How a carer gets in: recorded once, replaced when it changes.

The note is read on a doorstep, so the tests care that a new note replaces the
old one rather than piling up, and that what the carer sees on the day's sheet
is the current note.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import contacts, status
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_access_notes_are_recorded_on_the_client(desk: Database) -> None:
    updated = status.set_access(
        desk,
        CLOCK,
        client_id="cli_1",
        access_notes="key safe behind the bin store, 1234; front door sticks",
        pets="friendly cat called Bramble",
        actor="coordinator",
    )

    assert updated.access_notes.startswith("key safe behind")
    assert updated.pets == "friendly cat called Bramble"
    assert party_store.get_client(desk, "cli_1").access_notes == updated.access_notes


def test_a_new_note_replaces_the_old_one(desk: Database) -> None:
    status.set_access(
        desk, CLOCK, client_id="cli_1", access_notes="key safe 1234", pets="", actor="coordinator"
    )

    updated = status.set_access(
        desk,
        CLOCK,
        client_id="cli_1",
        access_notes="key safe changed to 8891",
        pets="",
        actor="coordinator",
    )

    assert updated.access_notes == "key safe changed to 8891"


def test_the_notes_are_trimmed_and_may_be_cleared(desk: Database) -> None:
    updated = status.set_access(
        desk, CLOCK, client_id="cli_1", access_notes="   ", pets="  ", actor="coordinator"
    )

    assert updated.access_notes == ""
    assert updated.pets == ""


def test_the_day_sheet_carries_the_access_note(desk: Database) -> None:
    from rotessa.cli import render

    status.set_access(
        desk,
        CLOCK,
        client_id="cli_1",
        access_notes="key safe behind the bin store",
        pets="",
        actor="coordinator",
    )
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    client = party_store.get_client(desk, "cli_1")

    payload = render.client_payload(client)

    assert payload["access_notes"] == "key safe behind the bin store"


def test_the_day_sheet_prints_the_access_note_under_the_table(desk: Database) -> None:
    from rotessa.cli import render
    from rotessa.store import visits as visit_store

    status.set_access(
        desk,
        CLOCK,
        client_id="cli_1",
        access_notes="key safe behind the bin store",
        pets="Bramble the cat",
        actor="coordinator",
    )
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    client = party_store.get_client(desk, "cli_1")

    payload = render.day_payload(visit_store.get(desk, visit.id), client, "CAR-001")
    text = render.day_text([(visit_store.get(desk, visit.id), client, "CAR-001")])

    assert payload["access_notes"] == "key safe behind the bin store"
    assert payload["pets"] == "Bramble the cat"
    assert "Access:" in text
    assert "key safe behind the bin store" in text
    assert "pets: Bramble the cat" in text


def test_a_client_with_no_door_note_is_a_gap(desk: Database) -> None:
    from rotessa.domain import reports

    gaps = reports.access_gaps(desk)

    assert [(gap.client_reference, gap.has_access, gap.has_emergency) for gap in gaps] == [
        ("CLI-0001", False, False)
    ]


def test_a_client_with_both_on_record_is_not_a_gap(desk: Database) -> None:
    from rotessa.domain import reports

    status.set_access(
        desk, CLOCK, client_id="cli_1", access_notes="key safe 1234", pets="", actor="coordinator"
    )
    contacts.add_contact(
        desk,
        CLOCK,
        client_id="cli_1",
        name="Ruth Mensah",
        telephone="07700 900123",
        is_emergency=True,
        actor="coordinator",
    )

    assert reports.access_gaps(desk) == []


def test_a_door_note_without_a_number_is_still_a_gap(desk: Database) -> None:
    from rotessa.domain import reports

    status.set_access(
        desk, CLOCK, client_id="cli_1", access_notes="key safe 1234", pets="", actor="coordinator"
    )

    gaps = reports.access_gaps(desk)

    assert [(gap.has_access, gap.has_emergency) for gap in gaps] == [(True, False)]
