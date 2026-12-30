"""The evacuation plan: how this person gets out, and who is told.

An inspection asks two questions about an evacuation plan. Does the client have
one, and is it current? A plan written two years ago describes a person who may
no longer walk the same way, so it is reviewed rather than written once.

The plan is replaced when it is reviewed, not appended to: a carer reads one
route out of the building, and a stale one beside it is a route somebody might
take.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, InputError, journal, new_id, require_text
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database
from rotessa.store.records import Client, Peep

#: How long a plan stays current before it is reviewed again.
REVIEW_DAYS = 365

MAX_TEXT_CHARS = 500


@dataclass(frozen=True, slots=True)
class PeepState:
    """Where one client stands: no plan, a stale one, or a current one."""

    client_reference: str
    client_name: str
    lives_alone: bool
    reviewed_on: date | None
    days_since_review: int | None
    state: str


def record(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    exits: str,
    actor: str,
    reviewed_on: date,
    lives_alone: bool,
    key_access: str = "",
    contact_name: str = "",
    contact_phone: str = "",
    mobility_needs: str = "",
) -> Peep:
    """Write the plan a client has now, replacing the one it supersedes."""
    client = party_store.get_client(database, client_id)
    cleaned_exits = require_text(
        exits,
        subject="exits",
        maximum=MAX_TEXT_CHARS,
        empty_message="an evacuation plan needs at least one way out",
    )
    today = clock.today()
    refuse_future(
        reviewed_on,
        today=today,
        field="reviewed_on",
        message="a plan cannot be reviewed in the future",
    )
    for field, value in (
        ("key_access", key_access),
        ("contact_name", contact_name),
        ("contact_phone", contact_phone),
        ("mobility_needs", mobility_needs),
    ):
        if len(value.strip()) > MAX_TEXT_CHARS:
            raise InputError(
                f"{field} is longer than {MAX_TEXT_CHARS} characters",
                context={"field": field},
            )
    if lives_alone and not contact_name.strip():
        raise InputError(
            "a client who lives alone needs somebody to ring",
            hint="record the contact with --contact-name and --contact-phone",
            context={"client": client.reference},
        )
    peep = Peep(
        id=new_id("pep", instant=clock.now()),
        client_id=client.id,
        exits=cleaned_exits,
        key_access=key_access.strip(),
        lives_alone=lives_alone,
        contact_name=contact_name.strip(),
        contact_phone=contact_phone.strip(),
        mobility_needs=mobility_needs.strip(),
        reviewed_on=reviewed_on,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        peep_store.replace(database, peep)
        journal(
            database,
            clock,
            actor,
            action="peep.record",
            entity="client",
            entity_id=client.id,
            detail={
                "client": client.reference,
                "reviewed_on": reviewed_on.isoformat(),
                "lives_alone": str(lives_alone),
            },
        )
    return peep


def for_client(database: Database, client_id: str) -> Peep | None:
    """The plan in force for one client, if there is one."""
    party_store.get_client(database, client_id)
    return peep_store.for_client(database, client_id)


def outstanding(database: Database, *, as_of: date) -> list[PeepState]:
    """Every active client and whether their plan is missing, stale or current."""
    rows: list[PeepState] = []
    for client in party_store.list_clients(database, status=ClientStatus.ACTIVE):
        rows.append(_state(client, peep_store.for_client(database, client.id), as_of=as_of))
    rows.sort(key=lambda row: (_ORDER[row.state], row.client_reference))
    return rows


_ORDER = {"missing": 0, "stale": 1, "current": 2}


def _state(client: Client, peep: Peep | None, *, as_of: date) -> PeepState:
    if peep is None:
        return PeepState(
            client_reference=client.reference,
            client_name=client.name,
            lives_alone=False,
            reviewed_on=None,
            days_since_review=None,
            state="missing",
        )
    days = (as_of - peep.reviewed_on).days
    return PeepState(
        client_reference=client.reference,
        client_name=client.name,
        lives_alone=peep.lives_alone,
        reviewed_on=peep.reviewed_on,
        days_since_review=days,
        state="stale" if days > REVIEW_DAYS else "current",
    )


def gaps(database: Database, *, as_of: date) -> list[PeepState]:
    """Active clients with no plan or a plan older than the review window."""
    return [row for row in outstanding(database, as_of=as_of) if row.state != "current"]
