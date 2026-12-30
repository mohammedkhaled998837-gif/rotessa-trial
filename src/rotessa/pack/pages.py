"""The pages of the inspection pack, one function each.

Every figure here was already computed somewhere in the tool: this module only
puts the same rows on a page a spreadsheet can open.
"""

from __future__ import annotations

from datetime import date

from rotessa.domain import complaint_reports, reports
from rotessa.domain import compliance as compliance_service
from rotessa.domain import credentials as credential_service
from rotessa.domain import incidents as incident_service
from rotessa.domain import medication as med_service
from rotessa.pack.base import PackFile, _row
from rotessa.store import absences as absence_store
from rotessa.store import contacts as contact_store
from rotessa.store import notes as note_store
from rotessa.store import parties as party_store
from rotessa.store import pauses as pause_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import reminders as reminder_store
from rotessa.store import returns as return_store
from rotessa.store import risks as risk_store
from rotessa.store import supervisions as supervision_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


def cover(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [("client", "scheduled", "covered", "completed", "missed")]
    for row in reports.cover(database, start=start, end=end):
        rows.append(
            _row(row.client_reference, row.scheduled, row.covered, row.completed, row.missed)
        )
    return PackFile(name="cover.csv", rows=tuple(rows))


def missed(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [("date", "window", "client", "reason")]
    for row in reports.missed(database, start=start, end=end):
        rows.append(_row(row.visit_date, row.window, row.client_reference, row.reason))
    return PackFile(name="missed.csv", rows=tuple(rows))


def medication(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        (
            "client",
            "due",
            "recorded",
            "given",
            "refused",
            "withheld",
            "unavailable",
            "adherence_bp",
        )
    ]
    for row in med_service.adherence(database, start=start, end=end):
        rows.append(
            _row(
                row.client_reference,
                row.due,
                row.recorded,
                row.given,
                row.refused,
                row.withheld,
                row.unavailable,
                row.adherence_bp,
            )
        )
    return PackFile(name="medication.csv", rows=tuple(rows))


def incidents(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        (
            "date",
            "client",
            "category",
            "severity",
            "summary",
            "action_taken",
            "reported_by",
            "state",
            "closed_on",
        )
    ]
    for incident in incident_service.for_period(database, start=start, end=end):
        client = party_store.get_client(database, incident.client_id)
        rows.append(
            _row(
                incident.occurred_on,
                client.reference,
                incident.category,
                incident.severity,
                incident.summary,
                incident.action_taken,
                incident.reported_by,
                incident.state,
                incident.closed_on,
            )
        )
    return PackFile(name="incidents.csv", rows=tuple(rows))


def risks(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [_row("client_id", "kind", "level", "assessed", "review_due")]
    for risk in risk_store.between(database, start=start, end=end):
        rows.append(
            _row(risk.client_id, risk.kind, risk.level, risk.assessed_on, risk.review_due_on)
        )
    return PackFile(name="risks.csv", rows=tuple(rows))


def clients(database: Database) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row(
            "reference",
            "name",
            "funder",
            "postcode",
            "access",
            "pets",
            "emergency_name",
            "emergency_phone",
        )
    ]
    for client in party_store.list_clients(database):
        funder = party_store.get_funder(database, client.funder_id)
        emergency = contact_store.for_client(database, client.id)
        first = next((contact for contact in emergency if contact.is_emergency), None)
        rows.append(
            _row(
                client.reference,
                client.name,
                funder.reference,
                client.postcode,
                client.access_notes,
                client.pets,
                "" if first is None else first.name,
                "" if first is None else first.telephone,
            )
        )
    return PackFile(name="clients.csv", rows=tuple(rows))


def incident_actions(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row("incident_id", "description", "owner", "due_on", "done_on", "done_by")
    ]
    for incident in incident_service.for_period(database, start=start, end=end):
        for action in incident_service.actions(database, incident.id):
            rows.append(
                _row(
                    incident.id,
                    action.description,
                    action.owner,
                    action.due_on,
                    action.done_on,
                    action.done_by,
                )
            )
    return PackFile(name="incident_actions.csv", rows=tuple(rows))


def notes(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [_row("visit_id", "written", "by", "note")]
    for note in note_store.between(database, start=start, end=end):
        rows.append(_row(note.visit_id, note.recorded_at, note.recorded_by, note.note))
    return PackFile(name="notes.csv", rows=tuple(rows))


def pauses(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [_row("client_id", "from", "to", "reason")]
    for pause in pause_store.between(database, start=start, end=end):
        rows.append(_row(pause.client_id, pause.starts_on, pause.ends_on, pause.reason))
    return PackFile(name="pauses.csv", rows=tuple(rows))


def reminders(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [_row("invoice_id", "sent_on", "channel", "note")]
    for reminder in reminder_store.between(database, start=start, end=end):
        rows.append(_row(reminder.invoice_id, reminder.sent_on, reminder.channel, reminder.note))
    return PackFile(name="reminders.csv", rows=tuple(rows))


def complaints(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row("reference", "received_on", "raised_by", "state", "acknowledged", "answered", "closed")
    ]
    for complaint in complaint_reports.for_period(database, start=start, end=end):
        rows.append(
            _row(
                complaint.reference,
                complaint.received_on,
                complaint.raised_by,
                complaint.state,
                complaint.acknowledged_on,
                complaint.responded_on,
                complaint.closed_on,
            )
        )
    return PackFile(name="complaints.csv", rows=tuple(rows))


def pay_lines(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row("period_start", "period_end", "carer_id", "minutes", "amount_cents", "paid_on")
    ]
    for line in pay_line_store.pay_lines_in(database, start=start, end=end):
        rows.append(
            _row(
                line.period_start,
                line.period_end,
                line.carer_id,
                line.minutes,
                line.amount_cents,
                line.paid_on,
            )
        )
    return PackFile(name="pay_lines.csv", rows=tuple(rows))


def clearances(database: Database, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        ("carer", "clearance", "reference", "expires", "days_left", "state")
    ]
    for row in credential_service.outstanding(database, as_of=end):
        rows.append(
            _row(
                row.carer_reference,
                row.kind,
                row.reference,
                row.expires_on,
                row.days_left,
                row.state,
            )
        )
    return PackFile(name="clearances.csv", rows=tuple(rows))


def supervisions(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [_row("carer", "kind", "held_on", "supervisor", "next_due_on")]
    for supervision in supervision_store.between(database, start=start, end=end):
        rows.append(
            _row(
                supervision.carer_id,
                supervision.kind,
                supervision.held_on,
                supervision.supervisor,
                supervision.next_due_on,
            )
        )
    return PackFile(name="supervisions.csv", rows=tuple(rows))


def absences(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row("carer", "kind", "from", "to", "days", "interviewed_on", "interviewed_by")
    ]
    for absence in absence_store.between(database, start=start, end=end):
        rows.append(
            _row(
                absence.carer_id,
                absence.kind,
                absence.starts_on,
                absence.ends_on,
                absence.days(as_of=absence.ends_on or end),
                absence.return_to_work_on,
                absence.interviewed_by,
            )
        )
    return PackFile(name="absences.csv", rows=tuple(rows))


def trainings(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row("carer", "course", "completed", "expires", "provider", "reference")
    ]
    for training in training_store.between(database, start=start, end=end):
        rows.append(
            _row(
                training.carer_id,
                training.course,
                training.completed_on,
                training.expires_on,
                training.provider,
                training.reference,
            )
        )
    return PackFile(name="trainings.csv", rows=tuple(rows))


def medicine_returns(database: Database, start: date, end: date) -> PackFile:
    rows: list[tuple[str, ...]] = [
        _row("client", "medicine", "quantity", "unit", "returned", "method", "received_by")
    ]
    for returned in return_store.between(database, start=start, end=end):
        rows.append(
            _row(
                returned.client_id,
                returned.medicine,
                returned.quantity,
                returned.unit,
                returned.returned_on,
                returned.method,
                returned.received_by,
            )
        )
    return PackFile(name="medicine_returns.csv", rows=tuple(rows))


def compliance(database: Database, start: date, end: date) -> PackFile:
    summary = compliance_service.summarise(database, start=start, end=end)
    rows: list[tuple[str, ...]] = [
        _row("figure", "value"),
        ("period_start", summary.period_start.isoformat()),
        ("period_end", summary.period_end.isoformat()),
        _row("visits_scheduled", summary.visits_scheduled),
        _row("visits_covered", summary.visits_covered),
        _row("visits_completed", summary.visits_completed),
        _row("visits_missed", summary.visits_missed),
        _row("cover_bp", summary.cover_bp),
        _row("completion_bp", summary.completion_bp),
        _row("doses_due", summary.doses_due),
        _row("doses_answered", summary.doses_answered),
        _row("medication_bp", summary.medication_bp),
        _row("reviews_overdue", summary.reviews_overdue),
        _row("unfunded_minutes", summary.unfunded_minutes),
        _row("credentials_expired", summary.credentials_expired),
        _row("credentials_missing", summary.credentials_missing),
        _row("credentials_expiring", summary.credentials_expiring),
        _row("visits_blocked_by_training", summary.visits_blocked_by_training),
        _row("clients_without_peep", summary.clients_without_peep),
        _row("peeps_stale", summary.peeps_stale),
        _row("complaints_open", summary.complaints_open),
        _row("incidents_open", summary.incidents_open),
    ]
    return PackFile(name="compliance.csv", rows=tuple(rows))
