"""Shared fixtures: a migrated database in a temporary directory."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from rotessa.store.database import Database
from rotessa.store.migrations import apply_migrations
from tests.desk_day import STAMP
from tests.factories import seed_desk


@pytest.fixture(autouse=True)
def initial_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ROTESSA_NOW", STAMP)


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One migrated database for the whole run, built once and copied per test.

    Every migration applies the same statements every time, and no test is meant to keep
    a change to the schema, so the work is done once: each test starts from a copy of the
    result rather than rebuilding it. A copy is a fresh file, so a test that writes still
    cannot see another test's rows.
    """
    path = tmp_path_factory.mktemp("template") / "rotessa.db"
    with Database.open(path) as opened:
        apply_migrations(opened, applied_at=STAMP)
    return path


@pytest.fixture
def database(tmp_path: Path, migrated_template: Path) -> Iterator[Database]:
    path = tmp_path / "rotessa.db"
    shutil.copyfile(migrated_template, path)
    with Database.open(path) as opened:
        yield opened


@pytest.fixture
def seeded(database: Database, request: pytest.FixtureRequest) -> None:
    """The standard desk, seeded at the test module's own clock.

    Modules that need a different funder cap or a different starting instant
    declare it as a module constant rather than writing their own fixture: the
    setup is the same everywhere, and one definition keeps it that way.
    """
    clock = getattr(request.module, "CLOCK", None)
    cap = getattr(request.module, "SEED_CAP", 600)
    assert clock is not None
    seed_desk(database, clock.now(), cap=cap)


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A database path in a temporary directory, wired through the environment."""
    database = tmp_path / "desk.db"
    monkeypatch.setenv("ROTESSA_DB", str(database))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    yield str(database)
