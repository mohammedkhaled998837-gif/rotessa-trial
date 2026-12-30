"""Carers and visits, as a person reads them."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing, money, table
from rotessa.domain.cover import Alternative, Proposal
from rotessa.domain.gaps import Gap
from rotessa.store.records import (
    Carer,
    CarerRate,
    Client,
    Visit,
    VisitNote,
)


def alternative_payload(row: Alternative) -> dict[str, Any]:
    return {
        "carer": row.carer_reference,
        "can_take": row.can_take,
        "reason": row.reason,
        "minutes_after": row.minutes_after,
    }


def alternatives_text(rows: Sequence[Alternative]) -> str:
    return listing(
        rows,
        "No active carers to consider.",
        ["Carer", "Verdict", "Minutes after", "Why not"],
        lambda row: [
            row.carer_reference,
            "can take it" if row.can_take else "cannot",
            str(row.minutes_after) if row.can_take else "-",
            row.reason or "-",
        ],
    )


def gap_payload(gap: Gap) -> dict[str, Any]:
    return {
        "visit_id": gap.visit_id,
        "client": gap.client_reference,
        "date": gap.visit_date.isoformat(),
        "window": gap.window,
        "task": gap.task,
        "reason": gap.reason,
        "eligible_carers": gap.eligible_carers,
    }


def proposal_payload(proposal: Proposal) -> dict[str, Any]:
    return {
        "visit_id": proposal.visit_id,
        "client": proposal.client_reference,
        "date": proposal.visit_date.isoformat(),
        "window": proposal.window,
        "carer": proposal.carer_reference,
        "minutes_after": proposal.minutes_after,
        "reason": proposal.reason,
    }


def proposals_text(proposals: Sequence[Proposal]) -> str:
    return listing(
        proposals,
        "No visits are waiting for a carer.",
        ["Date", "Window", "Client", "Proposed carer", "Minutes after", "Why not"],
        lambda row: [
            row.visit_date.isoformat(),
            row.window,
            row.client_reference,
            row.carer_reference or "-",
            str(row.minutes_after) if row.carer_reference else "-",
            row.reason or "-",
        ],
    )


def carer_rate_payload(rate: CarerRate) -> dict[str, Any]:
    return {
        "id": rate.id,
        "carer_id": rate.carer_id,
        "effective_from": rate.effective_from.isoformat(),
        "pay_rate_cents": rate.pay_rate_cents,
        "note": rate.note,
        "created_by": rate.created_by,
    }


def carer_rates_text(records: Sequence[CarerRate]) -> str:
    return listing(
        records,
        "No scheduled rates: the carer's own rate applies.",
        ["Effective from", "Pay/hour", "Note", "Set by"],
        lambda record: [
            record.effective_from.isoformat(),
            money(record.pay_rate_cents),
            record.note or "-",
            record.created_by,
        ],
    )


def carer_payload(carer: Carer, skills: Sequence[str]) -> dict[str, Any]:
    return {
        "id": carer.id,
        "reference": carer.reference,
        "name": carer.name,
        "employment_type": str(carer.employment_type),
        "contracted_minutes_per_week": carer.contracted_minutes_per_week,
        "pay_rate_cents": carer.pay_rate_cents,
        "status": str(carer.status),
        "skills": list(skills),
    }


def carers_text(records: Sequence[Carer]) -> str:
    return listing(
        records,
        "No carers.",
        ["Reference", "Name", "Type", "Contract", "Pay/hour", "Status"],
        lambda record: [
            record.reference,
            record.name,
            str(record.employment_type),
            f"{record.contracted_minutes_per_week} min",
            money(record.pay_rate_cents),
            str(record.status),
        ],
    )


def visit_payload(
    visit: Visit, client_reference: str, carer_reference: str | None
) -> dict[str, Any]:
    return {
        "id": visit.id,
        "client": client_reference,
        "carer": carer_reference,
        "date": visit.visit_date.isoformat(),
        "window": visit.window,
        "duration_minutes": visit.duration_minutes,
        "task": visit.task,
        "required_skill": visit.required_skill,
        "state": str(visit.state),
        "minutes_delivered": visit.minutes_delivered,
        "outcome_note": visit.outcome_note,
    }


def day_payload(visit: Visit, client: Client, carer_reference: str) -> dict[str, Any]:
    """One visit on the day sheet, with what the carer needs at the door."""
    payload = visit_payload(visit, client.reference, carer_reference or None)
    payload["access_notes"] = client.access_notes
    payload["pets"] = client.pets
    return payload


def visits_text(rows: Sequence[tuple[Visit, str, str]]) -> str:
    """Rows of (visit, client reference, carer reference)."""
    if not rows:
        return "No visits."
    return _visit_table(rows)


def day_text(rows: Sequence[tuple[Visit, Client, str]]) -> str:
    """The day sheet, with a line under the table for each door that needs one."""
    if not rows:
        return "No visits."
    sheet = _visit_table([(visit, client.reference, carer) for visit, client, carer in rows])
    notes = [
        f"  {client.reference}: {client.access_notes}"
        + (f" (pets: {client.pets})" if client.pets else "")
        for _, client, _ in rows
        if client.access_notes or client.pets
    ]
    if not notes:
        return sheet
    return sheet + "\n\nAccess:\n" + "\n".join(notes)


def _visit_table(rows: Sequence[tuple[Visit, str, str]]) -> str:
    """The visit table every sheet shares: visit, client reference, carer."""
    return table(
        ["Date", "Window", "Client", "Carer", "Task", "State"],
        [
            [
                visit.visit_date.isoformat(),
                visit.window,
                client,
                carer or "-",
                visit.task,
                str(visit.state),
            ]
            for visit, client, carer in rows
        ],
    )


def note_payload(note: VisitNote) -> dict[str, Any]:
    return {
        "id": note.id,
        "visit_id": note.visit_id,
        "note": note.note,
        "recorded_at": note.recorded_at.isoformat(),
        "recorded_by": note.recorded_by,
    }


def notes_text(notes: Sequence[VisitNote]) -> str:
    return listing(
        notes,
        "No notes on that visit.",
        ["Written", "By", "Note"],
        lambda note: [
            note.recorded_at.strftime("%Y-%m-%d %H:%M"),
            note.recorded_by,
            note.note,
        ],
    )


def patterns_text(carer_reference: str, held: Sequence[tuple[int, str]]) -> str:
    """The weekly pattern as a person reads it, or a sentence saying there is none."""
    if not held:
        return f"{carer_reference} works every weekday."
    names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    rows = [[names[weekday], note or "-"] for weekday, note in held]
    return f"{carer_reference}\n" + table(["Never works", "Reason"], rows)
