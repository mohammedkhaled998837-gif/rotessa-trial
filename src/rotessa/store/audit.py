"""An append-only audit trail with a hash chain.

Every mutation Rotessa makes is written here with the actor who made it. Each
row's hash covers the previous row's hash and its own content, so deleting or
editing a row in the middle breaks the chain and :func:`verify_chain` names
the first row that no longer agrees.

This is tamper *evidence*, not tamper prevention: someone with write access to
the file could rebuild the chain from scratch. What it does guarantee is that
an accidental or casual edit cannot pass unnoticed, which is the failure mode
that actually happens.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from rotessa.errors import InputError
from rotessa.store.coerce import instant
from rotessa.store.database import Database
from rotessa.store.sql import limit_clause, limit_parameters

GENESIS_HASH = "0" * 64


@dataclass(frozen=True, slots=True)
class AuditEntry:
    id: int
    ts: datetime
    actor: str
    action: str
    entity: str
    entity_id: str
    detail: Mapping[str, Any]
    prev_hash: str
    hash: str


@dataclass(frozen=True, slots=True)
class ChainReport:
    """The result of re-walking the chain."""

    entries: int
    intact: bool
    first_broken_id: int | None

    def describe(self) -> str:
        if self.intact:
            return f"audit chain intact across {self.entries} entries"
        return f"audit chain broken at entry {self.first_broken_id} of {self.entries}"


def canonical_detail(detail: Mapping[str, Any]) -> str:
    """Stable JSON: sorted keys, no incidental whitespace."""
    return json.dumps(detail, sort_keys=True, separators=(",", ":"), default=str)


def _digest(
    *,
    prev_hash: str,
    ts: str,
    actor: str,
    action: str,
    entity: str,
    entity_id: str,
    detail_json: str,
) -> str:
    material = "\x1f".join((prev_hash, ts, actor, action, entity, entity_id, detail_json)).encode(
        "utf-8"
    )
    return hashlib.sha256(material).hexdigest()


def record(
    database: Database,
    *,
    ts: str,
    actor: str,
    action: str,
    entity: str,
    entity_id: str,
    detail: Mapping[str, Any],
) -> AuditEntry:
    """Append one entry, chained to the current tail.

    Must run inside the transaction that makes the change it describes, so an
    audit row can never survive a rolled-back write.
    """
    if not actor.strip():
        raise InputError(
            "every change needs a named actor",
            hint="pass --actor with the person or service making the change",
        )
    if not action.strip() or not entity.strip() or not entity_id.strip():
        raise InputError("audit entries need an action, an entity and an entity id")
    if not database.in_transaction:
        raise InputError(
            "audit entries are written inside the transaction they describe",
            hint="wrap the change and its audit entry in database.transaction()",
        )
    tail = database.query_one("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1")
    prev_hash = str(tail["hash"]) if tail is not None else GENESIS_HASH
    detail_json = canonical_detail(detail)
    digest = _digest(
        prev_hash=prev_hash,
        ts=ts,
        actor=actor,
        action=action,
        entity=entity,
        entity_id=entity_id,
        detail_json=detail_json,
    )
    database.execute(
        "INSERT INTO audit_log (ts, actor, action, entity, entity_id, detail_json, prev_hash, hash)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (ts, actor, action, entity, entity_id, detail_json, prev_hash, digest),
    )
    return AuditEntry(
        id=database.scalar_int("SELECT last_insert_rowid()"),
        ts=instant(ts, column="audit_log.ts"),
        actor=actor,
        action=action,
        entity=entity,
        entity_id=entity_id,
        detail=detail,
        prev_hash=prev_hash,
        hash=digest,
    )


def verify_chain(database: Database) -> ChainReport:
    """Recompute every hash and report the first entry that disagrees."""
    rows = database.query_all("SELECT * FROM audit_log ORDER BY id")
    prev_hash = GENESIS_HASH
    for row in rows:
        expected = _digest(
            prev_hash=prev_hash,
            ts=str(row["ts"]),
            actor=str(row["actor"]),
            action=str(row["action"]),
            entity=str(row["entity"]),
            entity_id=str(row["entity_id"]),
            detail_json=str(row["detail_json"]),
        )
        if str(row["prev_hash"]) != prev_hash or str(row["hash"]) != expected:
            return ChainReport(entries=len(rows), intact=False, first_broken_id=int(row["id"]))
        prev_hash = expected
    return ChainReport(entries=len(rows), intact=True, first_broken_id=None)


def _to_entry(row: Any) -> AuditEntry:
    return AuditEntry(
        id=int(row["id"]),
        ts=instant(str(row["ts"]), column="audit_log.ts"),
        actor=str(row["actor"]),
        action=str(row["action"]),
        entity=str(row["entity"]),
        entity_id=str(row["entity_id"]),
        detail=json.loads(str(row["detail_json"])),
        prev_hash=str(row["prev_hash"]),
        hash=str(row["hash"]),
    )


def entries_for(database: Database, *, entity: str, entity_id: str) -> list[AuditEntry]:
    """Every audit entry about one record, oldest first."""
    rows = database.query_all(
        "SELECT * FROM audit_log WHERE entity = ? AND entity_id = ? ORDER BY id",
        (entity, entity_id),
    )
    return [_to_entry(row) for row in rows]


def recent(database: Database, *, limit: int | None = None) -> list[AuditEntry]:
    """The newest entries, newest first."""
    if limit is not None and limit < 1:
        raise InputError("limit must be at least 1", context={"limit": str(limit)})
    rows = database.query_all(
        f"SELECT * FROM audit_log ORDER BY id DESC{limit_clause(limit)}", limit_parameters(limit)
    )
    return [_to_entry(row) for row in rows]
