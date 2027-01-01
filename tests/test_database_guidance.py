"""A new file and an older release need different instructions."""

import pytest

from rotessa.errors import StorageError
from rotessa.store import migrations
from rotessa.store.database import Database


def test_uninitialised_database_still_needs_setup() -> None:
    with Database.memory() as db:
        with pytest.raises(StorageError, match="has not been set up") as error:
            db.query_all("SELECT * FROM funders")
        assert error.value.hint == "run: rotessa db init"
        assert db.scalar_int("SELECT count(*) FROM sqlite_master") == 0


def test_old_schema_points_to_migrate(monkeypatch: pytest.MonkeyPatch) -> None:
    with Database.memory() as db:
        with monkeypatch.context() as patch:
            patch.setattr(migrations, "MIGRATIONS", migrations.MIGRATIONS[:1])
            migrations.apply_migrations(db, applied_at="2026-01-01T00:00:00+00:00")
        with pytest.raises(StorageError, match="needs migrating") as error:
            db.query_all("SELECT * FROM funder_rates")
        assert error.value.hint == "run: rotessa db migrate"
        assert migrations.applied_versions(db) == [1]
