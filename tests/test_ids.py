"""Identifiers sort by creation, carry their entity, and stay unique."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from rotessa.errors import InputError
from rotessa.ids import CROCKFORD_ALPHABET, ULID_LENGTH, id_instant, new_id, new_ulid

INSTANT = datetime(2026, 3, 2, 9, 15, tzinfo=timezone.utc)


def test_id_carries_the_prefix_and_a_ulid() -> None:
    identifier = new_id("cus", instant=INSTANT)
    prefix, _, ulid = identifier.partition("_")
    assert prefix == "cus"
    assert len(ulid) == ULID_LENGTH
    assert set(ulid) <= set(CROCKFORD_ALPHABET)


def test_ids_sort_in_creation_order() -> None:
    later = INSTANT + timedelta(seconds=1)
    first = new_id("agr", instant=INSTANT, entropy=lambda n: b"\x00" * n)
    second = new_id("agr", instant=later, entropy=lambda n: b"\x00" * n)
    assert first < second


def test_ids_are_unique_across_calls() -> None:
    seen = {new_id("uni", instant=INSTANT) for _ in range(2000)}
    assert len(seen) == 2000


def test_ulid_round_trips_to_its_instant() -> None:
    identifier = new_id("inv", instant=INSTANT)
    assert id_instant(identifier) == INSTANT


def test_entropy_is_used_verbatim() -> None:
    identifier = new_id("cus", instant=INSTANT, entropy=lambda n: b"\xff" * n)
    assert identifier.endswith("ZZZZZZZZZZZZZZZZ")


def test_entropy_must_be_ten_bytes() -> None:
    with pytest.raises(InputError):
        new_ulid(INSTANT, entropy=b"\x00" * 4)


def test_naive_instant_is_refused() -> None:
    with pytest.raises(InputError):
        new_ulid(datetime(2026, 3, 2, 9, 15))  # noqa: DTZ001


def test_unusable_prefix_is_refused() -> None:
    for prefix in ("Cus", "1cus", "c", "cu-st", ""):
        with pytest.raises(InputError):
            new_id(prefix, instant=INSTANT)


def test_a_foreign_identifier_is_refused() -> None:
    with pytest.raises(InputError):
        id_instant("not-a-rotessa-id")
