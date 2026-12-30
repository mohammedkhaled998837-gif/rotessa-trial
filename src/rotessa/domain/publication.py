"""Publishing a week of rota, and what that freezes.

A published week is a promise: the carer has been told which days they work and
the client has been told who is coming. The tool cannot un-tell either of them,
so a change to a published week is refused unless the caller says the carers
have been told about the change, and that statement is written into the audit
trail beside the move.
"""

from __future__ import annotations

from datetime import date

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.timeframe import week_bounds
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.ids import new_id
from rotessa.store import publications as publication_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import RotaPublication

MAX_NOTE_CHARS = 500


def publish(
    database: Database,
    clock: Clock,
    *,
    week_start: date,
    actor: str,
    note: str = "",
) -> RotaPublication:
    """Publish one rota week, which freezes changes until somebody says otherwise."""
    monday, sunday = week_bounds(week_start)
    if week_start != monday:
        raise InputError(
            "a rota week starts on a Monday",
            hint=f"the week containing that date starts on {monday.isoformat()}",
            context={"week_start": week_start.isoformat(), "monday": monday.isoformat()},
        )
    if publication_store.for_week(database, monday) is not None:
        raise DuplicateError(
            f"the week of {monday.isoformat()} is already published",
            hint="publish it again only after the changes are made and the carers told",
            context={"week_start": monday.isoformat()},
        )
    if not visit_store.between(database, start=monday, end=sunday):
        raise InputError(
            "there is nothing to publish in that week",
            hint="generate the visits first",
            context={"week_start": monday.isoformat()},
        )
    publication = RotaPublication(
        id=new_id("pub", instant=clock.now()),
        week_start=monday,
        note=note.strip()[:MAX_NOTE_CHARS],
        published_at=clock.now(),
        published_by=actor,
    )
    with database.transaction():
        publication_store.insert(database, publication)
        journal(
            database,
            clock,
            actor,
            action="rota.publish",
            entity="rota",
            entity_id=publication.id,
            detail={"week_start": monday.isoformat(), "note": publication.note},
        )
    return publication


def published(database: Database, day: date) -> RotaPublication | None:
    """The publication covering the week that contains this day, if there is one."""
    monday, _ = week_bounds(day)
    return publication_store.for_week(database, monday)


def require_republish(
    database: Database, day: date, *, told_carers: bool
) -> RotaPublication | None:
    """Refuse a change to a published week unless the caller says carers were told."""
    publication = published(database, day)
    if publication is not None and not told_carers:
        raise RuleError(
            f"the week of {publication.week_start.isoformat()} was published "
            f"by {publication.published_by}",
            hint="pass --after-publish once the carer has been told about the change",
            context={"week_start": publication.week_start.isoformat()},
        )
    return publication
