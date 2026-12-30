"""Funders, clients and care plans, as a person reads them."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing, money, table
from rotessa.domain.peep import PeepState
from rotessa.domain.timeframe import format_clock
from rotessa.store.records import (
    CarePlan,
    Client,
    ClientContact,
    ClientPause,
    Funder,
    FunderRate,
    Peep,
    PlanVisit,
)


def funder_payload(funder: Funder) -> dict[str, Any]:
    return {
        "id": funder.id,
        "reference": funder.reference,
        "name": funder.name,
        "hourly_rate_cents": funder.hourly_rate_cents,
        "funded_minutes_per_week": funder.funded_minutes_per_week,
        "retained_bp": funder.retained_bp,
        "payment_terms_days": funder.payment_terms_days,
        "status": str(funder.status),
    }


def rate_payload(rate: FunderRate) -> dict[str, Any]:
    return {
        "id": rate.id,
        "funder_id": rate.funder_id,
        "effective_from": rate.effective_from.isoformat(),
        "hourly_rate_cents": rate.hourly_rate_cents,
        "note": rate.note,
        "created_by": rate.created_by,
    }


def rates_text(records: Sequence[FunderRate]) -> str:
    return listing(
        records,
        "No scheduled rates: the funder's own rate applies.",
        ["Effective from", "Rate/hour", "Note", "Set by"],
        lambda record: [
            record.effective_from.isoformat(),
            money(record.hourly_rate_cents),
            record.note or "-",
            record.created_by,
        ],
    )


def funders_text(records: Sequence[Funder]) -> str:
    return listing(
        records,
        "No funders.",
        ["Reference", "Name", "Rate/hour", "Funded min/week", "Terms"],
        lambda record: [
            record.reference,
            record.name,
            money(record.hourly_rate_cents),
            "unlimited"
            if record.funded_minutes_per_week is None
            else str(record.funded_minutes_per_week),
            f"{record.payment_terms_days}d",
        ],
    )


def client_payload(client: Client) -> dict[str, Any]:
    return {
        "id": client.id,
        "reference": client.reference,
        "name": client.name,
        "funder_id": client.funder_id,
        "address_line1": client.address_line1,
        "city": client.city,
        "postcode": client.postcode,
        "telephone": client.telephone,
        "risk_flags": client.risk_flags,
        "access_notes": client.access_notes,
        "pets": client.pets,
        "status": str(client.status),
    }


def clients_text(records: Sequence[Client]) -> str:
    return listing(
        records,
        "No clients.",
        ["Reference", "Name", "Status", "City", "Risk flags"],
        lambda record: [
            record.reference,
            record.name,
            str(record.status),
            record.city or "",
            record.risk_flags or "",
        ],
    )


def plans_text(plans: Sequence[CarePlan]) -> str:
    return listing(
        plans,
        "No care plans.",
        ["Version", "State", "Starts", "Ends", "Review due"],
        lambda plan: [
            str(plan.version),
            str(plan.state),
            plan.starts_on.isoformat(),
            plan.ends_on.isoformat() if plan.ends_on else "-",
            plan.review_due_on.isoformat() if plan.review_due_on else "-",
        ],
    )


def plan_payload(plan: CarePlan, visits: Sequence[PlanVisit]) -> dict[str, Any]:
    return {
        "id": plan.id,
        "client_id": plan.client_id,
        "version": plan.version,
        "state": str(plan.state),
        "starts_on": plan.starts_on.isoformat(),
        "ends_on": plan.ends_on.isoformat() if plan.ends_on else None,
        "review_due_on": plan.review_due_on.isoformat() if plan.review_due_on else None,
        "lines": [
            {
                "weekday": visit.weekday,
                "window": f"{format_clock(visit.window_start_minute)}-"
                f"{format_clock(visit.window_end_minute)}",
                "duration_minutes": visit.duration_minutes,
                "required_skill": visit.required_skill,
                "task": visit.task,
            }
            for visit in visits
        ],
    }


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def plan_text(plan: CarePlan, visits: Sequence[PlanVisit]) -> str:
    lines = [
        f"plan v{plan.version}  [{plan.state}]  from {plan.starts_on.isoformat()}",
        f"  review due {plan.review_due_on.isoformat() if plan.review_due_on else '-'}",
    ]
    for visit in visits:
        skill = f"  skill {visit.required_skill}" if visit.required_skill else ""
        lines.append(
            f"  {WEEKDAYS[visit.weekday]} "
            f"{format_clock(visit.window_start_minute)}-{format_clock(visit.window_end_minute)} "
            f"{visit.duration_minutes}min  {visit.task}{skill}"
        )
    return "\n".join(lines)


def pauses_text(client_reference: str, held: Sequence[ClientPause]) -> str:
    """The pauses on a client, or a sentence saying the care was never paused."""
    if not held:
        return f"{client_reference} has never had a pause recorded."
    rows = [
        [pause.starts_on.isoformat(), pause.ends_on.isoformat(), pause.reason] for pause in held
    ]
    return f"{client_reference}\n" + table(["From", "To", "Reason"], rows)


def contact_payload(contact: ClientContact) -> dict[str, Any]:
    return {
        "id": contact.id,
        "client_id": contact.client_id,
        "name": contact.name,
        "relationship": contact.relationship,
        "telephone": contact.telephone,
        "is_emergency": contact.is_emergency,
        "note": contact.note,
    }


def contacts_text(client_reference: str, held: Sequence[ClientContact]) -> str:
    if not held:
        return f"{client_reference} has no contacts on record."
    rows = [
        [
            contact.name,
            contact.relationship or "-",
            contact.telephone,
            "yes" if contact.is_emergency else "-",
            contact.note or "-",
        ]
        for contact in held
    ]
    headers = ["Name", "Relationship", "Phone", "Emergency", "Note"]
    return f"{client_reference}\n" + table(headers, rows)


def peep_payload(peep: Peep) -> dict[str, Any]:
    return {
        "id": peep.id,
        "client_id": peep.client_id,
        "exits": peep.exits,
        "key_access": peep.key_access,
        "lives_alone": peep.lives_alone,
        "contact_name": peep.contact_name,
        "contact_phone": peep.contact_phone,
        "mobility_needs": peep.mobility_needs,
        "reviewed_on": peep.reviewed_on.isoformat(),
    }


def peep_text(peep: Peep | None, reference: str) -> str:
    if peep is None:
        return f"{reference} has no evacuation plan on record."
    lines = [
        f"Evacuation plan for {reference}, reviewed {peep.reviewed_on.isoformat()}",
        f"exits       {peep.exits}",
        f"keys        {peep.key_access or '-'}",
        f"lives alone {'yes' if peep.lives_alone else 'no'}",
        f"contact     {peep.contact_name or '-'} {peep.contact_phone or ''}".rstrip(),
        f"mobility    {peep.mobility_needs or '-'}",
    ]
    return "\n".join(lines)


def peep_state_payload(row: PeepState) -> dict[str, Any]:
    return {
        "client": row.client_reference,
        "client_name": row.client_name,
        "lives_alone": row.lives_alone,
        "reviewed_on": None if row.reviewed_on is None else row.reviewed_on.isoformat(),
        "days_since_review": row.days_since_review,
        "state": row.state,
    }


def peep_states_text(rows: Sequence[PeepState]) -> str:
    return listing(
        rows,
        "Every active client has a current evacuation plan.",
        ["Client", "Alone", "Reviewed", "Days", "State"],
        lambda row: [
            f"{row.client_reference} {row.client_name}".strip(),
            "yes" if row.lives_alone else "no",
            "-" if row.reviewed_on is None else row.reviewed_on.isoformat(),
            "-" if row.days_since_review is None else str(row.days_since_review),
            row.state,
        ],
    )
