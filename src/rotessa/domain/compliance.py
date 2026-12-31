"""One page a manager can read before an inspection.

Every number here already exists somewhere else in the tool: the cover report
knows which visits were planned and which happened, the medication record knows
which doses were answered, the plan register knows which reviews are overdue,
and delivered visits show what exceeds the cap. What was missing is the page that puts
them together, because the questions are asked together.

The summary never invents a rate. Where a figure is a share, it is basis points
computed from counts, and where a count is zero the share is reported as
complete rather than as a division by zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import complaint_reports, funding, reports
from rotessa.domain import coverage as cover_service
from rotessa.domain import credentials as credential_service
from rotessa.domain import incidents as incident_service
from rotessa.domain import medication as med_service
from rotessa.domain import peep as peep_service
from rotessa.domain.timeframe import week_bounds
from rotessa.errors import InputError, RuleError
from rotessa.store import parties, pricing, visits
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class ComplianceSummary:
    """The compliance picture for one period."""

    period_start: date
    period_end: date
    visits_scheduled: int
    visits_covered: int
    visits_completed: int
    visits_missed: int
    missed_reasons: tuple[tuple[str, int], ...]
    doses_due: int
    doses_answered: int
    reviews_overdue: int
    unfunded_minutes: int | None
    complaints_open: int
    incidents_open: int
    credentials_expired: int
    credentials_missing: int
    credentials_expiring: int
    visits_blocked_by_training: int
    clients_without_peep: int
    peeps_stale: int

    @property
    def cover_bp(self) -> int:
        """Visits that had a carer, as basis points of visits scheduled."""
        if self.visits_scheduled == 0:
            return 10_000
        return round(self.visits_covered * 10_000 / self.visits_scheduled)

    @property
    def completion_bp(self) -> int:
        """Visits actually delivered, as basis points of visits scheduled."""
        if self.visits_scheduled == 0:
            return 10_000
        return round(self.visits_completed * 10_000 / self.visits_scheduled)

    @property
    def medication_bp(self) -> int:
        """Doses with an answer, as basis points of doses due."""
        if self.doses_due == 0:
            return 10_000
        return round(self.doses_answered * 10_000 / self.doses_due)


def summarise(database: Database, *, start: date, end: date) -> ComplianceSummary:
    """Collect the period's compliance figures from the reports that own them."""
    if end < start:
        raise InputError(
            "the compliance period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    cover_rows = reports.cover(database, start=start, end=end)
    scheduled = sum(row.scheduled for row in cover_rows)
    covered = sum(row.covered for row in cover_rows)
    completed = sum(row.completed for row in cover_rows)
    missed_rows = reports.missed(database, start=start, end=end)
    tally: dict[str, int] = {}
    for row in missed_rows:
        tally[row.reason] = tally.get(row.reason, 0) + 1
    doses = med_service.adherence(database, start=start, end=end)
    open_incidents = incident_service.open_incidents(database, as_of=end)
    open_complaints = complaint_reports.open_complaints(database, as_of=end)
    shortfalls = cover_service.shortfalls(database, start=start, end=end)
    peep_gaps = peep_service.gaps(database, as_of=end)
    clearances = credential_service.count_by_state(
        credential_service.outstanding(database, as_of=end)
    )
    return ComplianceSummary(
        period_start=start,
        period_end=end,
        visits_scheduled=scheduled,
        visits_covered=covered,
        visits_completed=completed,
        visits_missed=len(missed_rows),
        missed_reasons=tuple(sorted(tally.items(), key=lambda item: (-item[1], item[0]))),
        doses_due=sum(row.due for row in doses),
        doses_answered=sum(row.recorded for row in doses),
        reviews_overdue=len(reports.reviews_due(database, as_of=end)),
        unfunded_minutes=_over_cap(database, start, end),
        complaints_open=len(open_complaints),
        incidents_open=len(open_incidents),
        credentials_expired=clearances["expired"],
        credentials_missing=clearances["missing"],
        credentials_expiring=clearances["expiring"],
        clients_without_peep=sum(1 for row in peep_gaps if row.state == "missing"),
        peeps_stale=sum(1 for row in peep_gaps if row.state == "stale"),
        visits_blocked_by_training=sum(1 for row in shortfalls if row.cause == "training"),
    )


def weeks_covered(start: date, end: date) -> int:
    """Distinct rota weeks the period touches, so a rate per week is honest."""
    return ((week_bounds(end)[0] - week_bounds(start)[0]).days // 7) + 1


def _over_cap(database: Database, start: date, end: date) -> int | None:
    """Include earlier deliveries in the opening week even if neither month has a bill."""
    monday = week_bounds(start)[0]
    by_client: dict[str, list[Visit]] = {}
    for visit in visits.completed_between(database, start=monday, end=end):
        by_client.setdefault(visit.client_id, []).append(visit)
    excess = 0
    for client_id, group in by_client.items():
        client = parties.get_client(database, client_id)
        funder = parties.get_funder(database, client.funder_id)
        terms = pricing.for_period(database, funder, monday, end)
        try:
            allocated = funding.allocate(group, cap_per_week=None, cap_on=terms.cap_on)
        except RuleError:
            return None
        excess += sum(a.unfunded_minutes for a in allocated if a.visit.visit_date >= start)
    return excess
