"""Writing the audit entry for a change, in the same breath as the change.

Every service in this package calls :func:`journal` inside the transaction it
is already holding, so a change without an audit entry, or an audit entry
without its change, is impossible.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from rotessa.clock import Clock, format_instant
from rotessa.store.audit import record
from rotessa.store.database import Database


def journal(
    database: Database,
    clock: Clock,
    actor: str,
    *,
    action: str,
    entity: str,
    entity_id: str,
    detail: Mapping[str, Any],
) -> None:
    """Append one audit entry for the change in progress."""
    record(
        database,
        ts=format_instant(clock.now()),
        actor=actor,
        action=action,
        entity=entity,
        entity_id=entity_id,
        detail=detail,
    )
