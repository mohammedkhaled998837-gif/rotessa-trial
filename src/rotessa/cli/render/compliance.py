"""The compliance page and the figures behind it."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing, percent
from rotessa.domain.compliance import ComplianceSummary
from rotessa.domain.continuity import ContinuityRow
from rotessa.domain.coverage import Shortfall
from rotessa.domain.medication import AdherenceRow
from rotessa.domain.money_reports import AgeingBucket, UnfundedByFunder
from rotessa.domain.reports import (
    CoverRow,
    MissedVisit,
    ReviewDue,
    UtilisationRow,
)


def compliance_payload(summary: ComplianceSummary) -> dict[str, Any]:
    return {
        "period_start": summary.period_start.isoformat(),
        "period_end": summary.period_end.isoformat(),
        "visits_scheduled": summary.visits_scheduled,
        "visits_covered": summary.visits_covered,
        "visits_completed": summary.visits_completed,
        "visits_missed": summary.visits_missed,
        "cover_bp": summary.cover_bp,
        "completion_bp": summary.completion_bp,
        "doses_due": summary.doses_due,
        "doses_answered": summary.doses_answered,
        "medication_bp": summary.medication_bp,
        "reviews_overdue": summary.reviews_overdue,
        "unfunded_minutes": summary.unfunded_minutes,
        "complaints_open": summary.complaints_open,
        "incidents_open": summary.incidents_open,
        "credentials_expired": summary.credentials_expired,
        "credentials_missing": summary.credentials_missing,
        "credentials_expiring": summary.credentials_expiring,
        "visits_blocked_by_training": summary.visits_blocked_by_training,
        "clients_without_peep": summary.clients_without_peep,
        "peeps_stale": summary.peeps_stale,
        "missed_reasons": [
            {"reason": reason, "count": count} for reason, count in summary.missed_reasons
        ],
    }


def compliance_text(summary: ComplianceSummary) -> str:
    lines = [
        f"Compliance {summary.period_start.isoformat()}..{summary.period_end.isoformat()}",
        f"visits      {summary.visits_scheduled} scheduled, "
        f"{summary.visits_covered} covered ({percent(summary.cover_bp)}), "
        f"{summary.visits_completed} completed ({percent(summary.completion_bp)}), "
        f"{summary.visits_missed} missed",
        f"medication  {summary.doses_answered} of {summary.doses_due} doses answered "
        f"({percent(summary.medication_bp)})",
        f"reviews     {summary.reviews_overdue} overdue at the end of the period",
        "unfunded    not known yet"
        if summary.unfunded_minutes is None
        else f"unfunded    {summary.unfunded_minutes} delivered minutes beyond the weekly cap",
        f"incidents   {summary.incidents_open} still open at the end of the period",
        f"complaints  {summary.complaints_open} still open at the end of the period",
        f"training    {summary.visits_blocked_by_training} uncovered visits a lapsed or "
        f"missing certificate kept off the rota",
        f"evacuation  {summary.clients_without_peep} active clients with no plan, "
        f"{summary.peeps_stale} whose plan is older than a year",
        f"clearances  {summary.credentials_expired} lapsed, "
        f"{summary.credentials_missing} not on record, "
        f"{summary.credentials_expiring} lapsing within 30 days",
    ]
    if summary.missed_reasons:
        lines.append("missed for")
        lines.extend(f"  {count:>3}  {reason}" for reason, count in summary.missed_reasons)
    return "\n".join(lines)


def adherence_payload(row: AdherenceRow) -> dict[str, Any]:
    return {
        "client": row.client_reference,
        "due": row.due,
        "recorded": row.recorded,
        "given": row.given,
        "refused": row.refused,
        "withheld": row.withheld,
        "unavailable": row.unavailable,
        "unrecorded": row.unrecorded,
        "adherence_bp": row.adherence_bp,
    }


def adherence_text(rows: Sequence[AdherenceRow]) -> str:
    return listing(
        rows,
        "No doses fell in that period.",
        ["Client", "Due", "Given", "Refused", "Withheld", "Unavailable", "No answer", "Adherence"],
        lambda row: [
            row.client_reference,
            str(row.due),
            str(row.given),
            str(row.refused),
            str(row.withheld),
            str(row.unavailable),
            str(row.unrecorded),
            f"{row.adherence_bp / 100:.1f}%",
        ],
    )


def cover_payload(row: CoverRow) -> dict[str, Any]:
    return {
        "client": row.client_reference,
        "scheduled": row.scheduled,
        "covered": row.covered,
        "completed": row.completed,
        "missed": row.missed,
        "cover_bp": row.cover_bp,
    }


def missed_payload(row: MissedVisit) -> dict[str, Any]:
    return {
        "visit_id": row.visit_id,
        "date": row.visit_date.isoformat(),
        "window": row.window,
        "client": row.client_reference,
        "reason": row.reason,
    }


def utilisation_payload(row: UtilisationRow) -> dict[str, Any]:
    return {
        "carer": row.carer_reference,
        "visits": row.visits,
        "delivered_minutes": row.delivered_minutes,
        "contracted_minutes": row.contracted_minutes,
        "utilisation_bp": row.utilisation_bp,
    }


def continuity_payload(row: ContinuityRow) -> dict[str, Any]:
    return {
        "client": row.client_reference,
        "visits": row.visits,
        "with_usual_carer": row.with_usual_carer,
        "continuity_bp": row.continuity_bp,
    }


def reviews_payload(row: ReviewDue) -> dict[str, Any]:
    return {
        "client": row.client_reference,
        "plan_version": row.plan_version,
        "review_due_on": row.review_due_on.isoformat(),
        "days_overdue": row.days_overdue,
    }


def ageing_payload(row: AgeingBucket) -> dict[str, Any]:
    return {
        "bucket": row.label,
        "invoices": row.invoice_count,
        "due_cents": row.due_cents,
    }


def shortfall_payload(row: Shortfall) -> dict[str, Any]:
    return {
        "visit_id": row.visit_id,
        "client": row.client_reference,
        "date": row.visit_date.isoformat(),
        "window": row.window,
        "cause": row.cause,
        "reason": row.reason,
        "refused_carers": row.refused_carers,
    }


def shortfalls_text(rows: Sequence[Shortfall]) -> str:
    return listing(
        rows,
        "Every visit in that period has a carer on it.",
        ["Visit", "Client", "Day", "Window", "Cause", "Why"],
        lambda row: [
            row.visit_id,
            row.client_reference,
            row.visit_date.isoformat(),
            row.window,
            row.cause,
            row.reason,
        ],
    )


def unfunded_text(rows: Sequence[UnfundedByFunder]) -> str:
    return listing(
        rows,
        "No minutes were delivered beyond a funder's cap in that period.",
        ["Funder", "Minutes", "Invoices"],
        lambda row: [row.funder_reference, str(row.minutes), str(row.invoices)],
    )
