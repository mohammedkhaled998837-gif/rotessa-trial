"""Is this deployment able to do its job?

A health answer has to be honest enough to page someone: the database must
open, the schema must be the one this build expects, and the audit chain must
still verify. Anything less is a yes that hides a no.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rotessa.store.audit import verify_chain
from rotessa.store.database import Database
from rotessa.store.migrations import MIGRATIONS, schema_version


@dataclass(frozen=True, slots=True)
class Health:
    """The state of one deployment, as a supervisor would ask for it."""

    schema_version: int
    expected_schema_version: int
    integrity: str
    audit_entries: int
    audit_intact: bool
    first_broken_entry: int | None

    @property
    def ready(self) -> bool:
        """Whether the schema is the one this build was written for."""
        return self.schema_version == self.expected_schema_version

    @property
    def ok(self) -> bool:
        """Whether everything a request depends on is healthy right now."""
        return self.ready and self.integrity == "ok" and self.audit_intact

    def payload(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "ready": self.ready,
            "schema_version": self.schema_version,
            "expected_schema_version": self.expected_schema_version,
            "integrity": self.integrity,
            "audit": {
                "entries": self.audit_entries,
                "intact": self.audit_intact,
                "first_broken_entry": self.first_broken_entry,
            },
        }


def check(database: Database) -> Health:
    """Read the deployment's health from the database itself."""
    report = verify_chain(database)
    return Health(
        schema_version=schema_version(database),
        expected_schema_version=len(MIGRATIONS),
        integrity=str(database.scalar("PRAGMA integrity_check")),
        audit_entries=report.entries,
        audit_intact=report.intact,
        first_broken_entry=report.first_broken_id,
    )
