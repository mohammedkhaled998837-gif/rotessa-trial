"""What can go wrong caring for this client, and whether anyone looked lately.

A risk assessment is a dated judgement, not a flag on the client: it is
reviewed, and the review date is what an inspection asks about. So a new
assessment is a new row and the one it replaces stays behind it, exactly as a
care plan version does.

One assessment changes what the rota may do. A client with a high
moving-and-handling risk cannot be visited by a carer who has not been trained
for it, so the requirement is read from the register rather than repeated on
every plan line.
"""

from __future__ import annotations

from datetime import date, timedelta

from rotessa.domain.base import Clock, DuplicateError, InputError, journal, new_id, require_text
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import ClientStatus, RiskKind, RiskLevel
from rotessa.store import parties as party_store
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import Client, ClientRisk

DEFAULT_REVIEW_DAYS = 365
MAX_ASSESSMENT_CHARS = 2_000

#: The skill a high moving-and-handling risk makes mandatory on a visit.
HANDLING_SKILL = "moving_and_handling"


def assess(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    kind: RiskKind,
    level: RiskLevel,
    assessment: str,
    assessed_on: date,
    actor: str,
    review_due_on: date | None = None,
) -> ClientRisk:
    """Write one assessment onto a client's register."""
    client = party_store.get_client(database, client_id)
    cleaned = require_text(
        assessment,
        subject="assessment",
        maximum=MAX_ASSESSMENT_CHARS,
        empty_message="an assessment needs a sentence about the risk and what to do about it",
        empty_hint="a level on its own tells the carer nothing",
    )
    today = clock.today()
    refuse_future(
        assessed_on,
        today=today,
        field="assessed_on",
        message="that assessment is dated in the future",
    )
    due = review_due_on or assessed_on + timedelta(days=DEFAULT_REVIEW_DAYS)
    if due <= assessed_on:
        raise InputError(
            "the review is due on or before the day of the assessment",
            context={"assessed_on": assessed_on.isoformat(), "review_due_on": due.isoformat()},
        )
    for existing in risk_store.for_client(database, client.id):
        if existing.kind is kind and existing.assessed_on == assessed_on:
            raise DuplicateError(
                f"{client.reference} already has a {kind} assessment from that day",
                hint="a review is a new assessment date, not a second row on the same day",
                context={"client": client.reference, "kind": str(kind)},
            )
    risk = ClientRisk(
        id=new_id("rsk", instant=clock.now()),
        client_id=client.id,
        kind=kind,
        level=level,
        assessment=cleaned,
        assessed_on=assessed_on,
        review_due_on=due,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        risk_store.insert(database, risk)
        journal(
            database,
            clock,
            actor,
            action="risk.assess",
            entity="client",
            entity_id=client.id,
            detail={
                "client": client.reference,
                "kind": str(kind),
                "level": str(level),
                "review_due_on": due.isoformat(),
            },
        )
    return risk


def current(database: Database, client_id: str) -> dict[RiskKind, ClientRisk]:
    """The assessment in force for each kind on one client."""
    return risk_store.latest_per_kind(database, client_id)


def required_skill(database: Database, client_id: str) -> str | None:
    """The skill a visit to this client needs because of a current risk.

    Only a high handling risk creates one. A medium risk is a thing to know and
    a thing to review, and it does not take the rota off the road.
    """
    held = current(database, client_id).get(RiskKind.MOVING_AND_HANDLING)
    if held is None or held.level is not RiskLevel.HIGH:
        return None
    return HANDLING_SKILL


def reviews_due(database: Database, *, as_of: date) -> list[ClientRisk]:
    """Current assessments whose review date has passed, oldest first."""
    rows: list[ClientRisk] = []
    for client in _active_clients(database):
        for risk in current(database, client.id).values():
            if risk.review_due_on <= as_of:
                rows.append(risk)
    rows.sort(key=lambda risk: (risk.review_due_on, risk.client_id, str(risk.kind)))
    return rows


def _active_clients(database: Database) -> list[Client]:
    return party_store.list_clients(database, status=ClientStatus.ACTIVE)
