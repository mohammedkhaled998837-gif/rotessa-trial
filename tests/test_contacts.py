"""The people to ring about a client: who, on what number, and who first."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import contacts
from rotessa.errors import DuplicateError, InputError
from rotessa.store.database import Database
from tests.factories import seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def add(desk: Database, **kwargs: object) -> object:
    fields: dict[str, object] = {
        "client_id": "cli_1",
        "name": "Ruth Mensah",
        "telephone": "07700 900123",
        "relationship": "daughter",
        "actor": "coordinator",
    }
    fields.update(kwargs)
    return contacts.add_contact(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_contact_is_recorded_and_listed(desk: Database) -> None:
    add(desk)

    held = contacts.contacts(desk, "cli_1")

    assert [(contact.name, contact.relationship) for contact in held] == [
        ("Ruth Mensah", "daughter")
    ]


def test_the_emergency_contact_comes_first(desk: Database) -> None:
    add(desk, name="Dr Okafor", telephone="0113 496 0000", relationship="GP")
    add(desk, name="Ruth Mensah", telephone="07700 900123", is_emergency=True)

    held = contacts.contacts(desk, "cli_1")

    assert held[0].name == "Ruth Mensah"
    assert contacts.emergency_contact(desk, "cli_1") is not None


def test_the_same_number_twice_is_refused(desk: Database) -> None:
    add(desk)

    with pytest.raises(DuplicateError) as caught:
        add(desk, name="Ruth M", telephone="07700 900123")

    assert "already the contact" in str(caught.value)


def test_a_contact_needs_a_number(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        add(desk, telephone="   ")

    assert "needs a telephone number" in str(caught.value)


def test_a_contact_needs_a_name(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        add(desk, name="  ")

    assert "needs a name" in str(caught.value)


def test_a_client_with_no_contacts_has_no_emergency_contact(desk: Database) -> None:
    assert contacts.emergency_contact(desk, "cli_1") is None
