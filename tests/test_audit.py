"""The audit trail records who changed what, and notices when a row is edited."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from rotessa.errors import InputError
from rotessa.store.audit import (
    GENESIS_HASH,
    entries_for,
    recent,
    record,
    verify_chain,
)
from rotessa.store.database import Database
from rotessa.store.migrations import apply_migrations

STAMP = "2026-03-02T09:00:00Z"


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    with Database.open(tmp_path / "rotessa.db") as opened:
        apply_migrations(opened, applied_at=STAMP)
        yield opened


def write(database: Database, action: str = "customer.create", actor: str = "desk") -> None:
    with database.transaction():
        record(
            database,
            ts=STAMP,
            actor=actor,
            action=action,
            entity="customer",
            entity_id="cus_01",
            detail={"name": "Northgate Civils"},
        )


def test_first_entry_chains_from_genesis(database: Database) -> None:
    write(database)
    entry = recent(database)[0]
    assert entry.prev_hash == GENESIS_HASH
    assert len(entry.hash) == 64


def test_entries_chain_to_their_predecessor(database: Database) -> None:
    write(database)
    write(database, action="customer.update")
    entries = entries_for(database, entity="customer", entity_id="cus_01")
    assert len(entries) == 2
    assert entries[1].prev_hash == entries[0].hash


def test_chain_verifies_when_untouched(database: Database) -> None:
    write(database)
    write(database, action="customer.update")
    report = verify_chain(database)
    assert report.intact
    assert report.entries == 2
    assert "intact" in report.describe()


def test_editing_an_entry_breaks_the_chain(database: Database) -> None:
    write(database)
    write(database, action="customer.update")
    database.execute('UPDATE audit_log SET detail_json = \'{"name":"Someone Else"}\' WHERE id = 1')
    report = verify_chain(database)
    assert not report.intact
    assert report.first_broken_id == 1
    assert "broken" in report.describe()


def test_deleting_an_entry_breaks_the_chain(database: Database) -> None:
    write(database)
    write(database, action="customer.update")
    database.execute("DELETE FROM audit_log WHERE id = 1")
    report = verify_chain(database)
    assert not report.intact
    assert report.first_broken_id == 2


def test_a_blank_actor_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        write(database, actor="   ")


def test_entries_are_only_written_inside_a_transaction(database: Database) -> None:
    with pytest.raises(InputError):
        record(
            database,
            ts=STAMP,
            actor="desk",
            action="customer.create",
            entity="customer",
            entity_id="cus_01",
            detail={},
        )


def test_blank_fields_are_refused(database: Database) -> None:
    with pytest.raises(InputError):
        with database.transaction():
            record(
                database,
                ts=STAMP,
                actor="desk",
                action=" ",
                entity="customer",
                entity_id="cus_01",
                detail={},
            )


def test_an_entry_rolls_back_with_its_transaction(database: Database) -> None:
    with pytest.raises(RuntimeError):
        with database.transaction():
            record(
                database,
                ts=STAMP,
                actor="desk",
                action="customer.create",
                entity="customer",
                entity_id="cus_01",
                detail={},
            )
            raise RuntimeError("boom")
    assert recent(database) == []


def test_recent_reports_newest_first(database: Database) -> None:
    write(database, action="first")
    write(database, action="second")
    assert [entry.action for entry in recent(database)] == ["second", "first"]


def test_recent_refuses_a_non_positive_limit(database: Database) -> None:
    with pytest.raises(InputError):
        recent(database, limit=0)
