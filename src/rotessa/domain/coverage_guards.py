"""The refusals that stop a visit being given to a carer it cannot be given to.

They are the same rules whether a coordinator assigns by hand, the cover run
proposes, or an existing visit is moved to another window: the client's care has
to be live and not paused, the carer has to be free that day, and the week's
minutes have to stay inside their contract. They live here so every path that
puts a visit in a carer's diary refuses for the same reasons, and so the
assignment function reads as what it does rather than as a list of objections.
"""

from __future__ import annotations

from datetime import date

from rotessa.domain.carers import WEEKDAY_NAMES
from rotessa.domain.pauses import covering as pause_covering
from rotessa.domain.timeframe import week_bounds
from rotessa.errors import ConflictError, RuleError
from rotessa.specs.enums import ClientStatus
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Visit


def refuse_unassignable_client(database: Database, visit: Visit) -> None:
    """Refuse a visit whose client cannot be sent anybody, with the reason."""
    client = party_store.get_client(database, visit.client_id)
    if client.status is not ClientStatus.ACTIVE:
        raise RuleError(
            "that client's care is not active",
            hint="reactivate the client before scheduling their visits",
            context={"client": client.reference, "status": str(client.status)},
        )
    suspended = pause_covering(database, client_id=visit.client_id, day_on=visit.visit_date)
    if suspended is not None:
        raise RuleError(
            f"that client's care is paused until {suspended.ends_on.isoformat()}",
            hint=f"recorded as: {suspended.reason}",
            context={"client": client.reference, "date": visit.visit_date.isoformat()},
        )


def unavailable_reason(database: Database, *, carer_id: str, day_on: date) -> str | None:
    """Why the carer cannot work that day: booked leave, or a weekly pattern.

    Leave is checked first because it is the dated exception; a carer who never
    works Fridays and is also on leave this Friday should be told the leave.
    """
    entries = carer_store.unavailable_between(
        database, start=day_on, end=day_on, carer_ids=[carer_id]
    ).get(carer_id, [])
    note = (
        None
        if entries
        else dict(carer_store.patterns_for(database, carer_id)).get(day_on.weekday())
    )
    return day_off_reason(entries, day_on.weekday(), note)


def day_off_reason(
    entries: list[tuple[date, date, str]], weekday: int, note: str | None
) -> str | None:
    if entries:
        return f"unavailable: {entries[0][2]}"
    if note is None:
        return None
    phrase = f"never works {WEEKDAY_NAMES[weekday]}s"
    return phrase + (f": {note}" if note else "")


def refuse_unavailable_carer(database: Database, carer: Carer, *, day_on: date) -> None:
    """Refuse a day the carer cannot work, naming the leave or the pattern."""
    reason = unavailable_reason(database, carer_id=carer.id, day_on=day_on)
    if reason is not None:
        raise ConflictError(
            "that carer is unavailable on the visit date",
            hint=f"recorded as: {reason}",
            context={"carer": carer.reference, "date": day_on.isoformat()},
        )


def refuse_contracted_hours(
    database: Database,
    carer: Carer,
    *,
    day_on: date,
    minutes: int,
    replacing_minutes: int = 0,
) -> None:
    """Refuse a week that would run past the carer's contracted minutes.

    ``replacing_minutes`` is the time the visit already holds in that week, so a
    visit being lengthened is measured by the difference rather than counted twice.
    """
    week_start, week_end = week_bounds(day_on)
    committed = visit_store.carer_minutes_between(
        database, carer_id=carer.id, start=week_start, end=week_end
    )
    total = committed - replacing_minutes + minutes
    if total > carer.contracted_minutes_per_week:
        raise RuleError(
            "that carer would go past their contracted hours",
            hint=(
                f"{committed} minutes already committed this week against "
                f"{carer.contracted_minutes_per_week}"
            ),
            context={
                "carer": carer.reference,
                "committed_minutes": committed,
                "visit_minutes": minutes,
            },
        )
