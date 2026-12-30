"""Pausing a client's care, and what the rota does with the pause.

A pause is not a cancellation and not a plan change. The plan is still what the
client needs; there is simply nobody at home to receive it. So the pause is a
dated period with a reason, the rota generates nothing inside it, and a visit
that lands inside one is refused with the reason a coordinator needs when the
client asks why nobody came.
"""

from __future__ import annotations

from datetime import date

from rotessa.clock import Clock, format_instant
from rotessa.domain.journal import journal
from rotessa.domain.text import require_text
from rotessa.errors import ConflictError, InputError
from rotessa.ids import new_id
from rotessa.store import parties as party_store
from rotessa.store import pauses as pause_store
from rotessa.store.database import Database
from rotessa.store.records import ClientPause

MAX_REASON_CHARS = 500


def pause(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    starts_on: date,
    ends_on: date,
    reason: str,
    actor: str,
    release_visits: bool = False,
) -> ClientPause:
    """Suspend a client's care for a stretch of days.

    A pause takes days out of the diary, so the visits already booked inside it are care nobody will
    deliver. They are refused unless the caller asks for them to go back to the unassigned pool.
    """
    client = party_store.get_client(database, client_id)
    cleaned = require_text(
        reason,
        subject="reason",
        maximum=MAX_REASON_CHARS,
        empty_message="a pause needs a reason",
        empty_hint="hospital, respite, a family holiday: the rota report repeats it",
    )
    if ends_on < starts_on:
        raise InputError(
            "the pause ends before it starts",
            context={"starts_on": starts_on.isoformat(), "ends_on": ends_on.isoformat()},
        )
    for existing in pause_store.overlapping(
        database, client_id=client.id, start=starts_on, end=ends_on
    ):
        raise ConflictError(
            "that client's care is already paused in those days",
            hint=f"the existing pause runs {existing.starts_on.isoformat()} to "
            f"{existing.ends_on.isoformat()}",
            context={"client": client.reference, "pause": existing.id},
        )
    record = ClientPause(
        id=new_id("pau", instant=clock.now()),
        client_id=client.id,
        starts_on=starts_on,
        ends_on=ends_on,
        reason=cleaned,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        released = pause_store.insert(
            database,
            record,
            release=release_visits,
            updated_at=format_instant(clock.now()),
            message=f"{client.reference} already has {{count}} visit(s) booked in the pause",
            hint="pass --release to return them to the unassigned pool, or pause other days",
        )
        journal(
            database,
            clock,
            actor,
            action="client.pause",
            entity="client",
            entity_id=client.id,
            detail={
                "client": client.reference,
                "from": starts_on.isoformat(),
                "to": ends_on.isoformat(),
                "reason": cleaned,
                "released": len(released),
            },
        )
    return record


def covering(database: Database, *, client_id: str, day_on: date) -> ClientPause | None:
    """The pause covering one day, if the client's care is suspended then."""
    found = pause_store.overlapping(database, client_id=client_id, start=day_on, end=day_on)
    return found[0] if found else None


def pauses(database: Database, client_id: str) -> list[ClientPause]:
    """Every pause on one client, oldest first."""
    party_store.get_client(database, client_id)
    return pause_store.for_client(database, client_id)
