"""The numbers an agency is judged on.

**Cover rate** - of the visits that were scheduled, how many a carer was
placed on. An uncovered visit is care that did not happen, so this is the
first number to look at.

**Missed visits** - scheduled, assigned, and still not delivered. This is the
number an inspector asks for, and it is reported with the reasons.

**Carer utilisation** - delivered minutes against contracted minutes. A carer
at 100% has no slack, which is a risk rather than a triumph.

**Unfunded minutes** - care delivered beyond what the funder will pay for. It
is reported, never trimmed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo
from typing import Any

from rotessa.clock import UTC
from rotessa.domain.timeframe import format_clock, week_bounds
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, ClientStatus, VisitState
from rotessa.store import carers as carer_store
from rotessa.store import contacts as contact_store
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.coerce import day, instant
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CoverRow:
    """One client's scheduled visits and how many got a carer."""

    client_reference: str
    scheduled: int
    covered: int
    completed: int
    missed: int

    @property
    def cover_bp(self) -> int:
        if self.scheduled == 0:
            return 0
        return round(self.covered * 10_000 / self.scheduled)


@dataclass(frozen=True, slots=True)
class UtilisationRow:
    """One carer's delivered minutes against their contract."""

    carer_reference: str
    contracted_minutes: int
    delivered_minutes: int
    visits: int

    @property
    def utilisation_bp(self) -> int:
        if self.contracted_minutes == 0:
            return 0
        return round(self.delivered_minutes * 10_000 / self.contracted_minutes)


@dataclass(frozen=True, slots=True)
class MissedVisit:
    """A visit that did not happen, with the reason recorded against it."""

    visit_id: str
    client_reference: str
    visit_date: date
    window: str
    reason: str


@dataclass(frozen=True, slots=True)
class LateStart:
    """One visit that began after the window it was booked into had closed."""

    visit_id: str
    client_reference: str
    carer_reference: str
    visit_date: date
    window: str
    started_at_minute: int
    late_minutes: int


@dataclass(frozen=True, slots=True)
class UnnotedVisit:
    """A visit that was delivered and has nothing written about it."""

    visit_id: str
    client_reference: str
    carer_reference: str
    visit_date: date
    window: str
    minutes_delivered: int


@dataclass(frozen=True, slots=True)
class ClientGap:
    """A client whose door note or emergency contact is missing."""

    client_reference: str
    name: str
    has_access: bool
    has_emergency: bool


def _validate(start: date, end: date) -> None:
    if end < start:
        raise InputError(
            "the report window ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )


def _window_of(row: Any) -> str:
    """The booked window of one joined visit row, as ``HH:MM-HH:MM``."""
    start = int(str(row["window_start_minute"]))
    end = int(str(row["window_end_minute"]))
    return f"{format_clock(start)}-{format_clock(end)}"


def _carer_of(row: Any) -> str:
    """The carer's reference, or an empty string when nobody is assigned."""
    reference = row["carer_reference"]
    return "" if reference is None else str(reference)


def cover(database: Database, *, start: date, end: date) -> list[CoverRow]:
    """Scheduled visits per client, and how many were covered and completed."""
    _validate(start, end)
    rows = database.query_all(
        "SELECT c.reference AS client_reference, "
        "  count(v.id) AS scheduled, "
        "  sum(CASE WHEN v.carer_id IS NOT NULL THEN 1 ELSE 0 END) AS covered, "
        "  sum(CASE WHEN v.state = 'completed' THEN 1 ELSE 0 END) AS completed, "
        "  sum(CASE WHEN v.state = 'missed' THEN 1 ELSE 0 END) AS missed "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state <> 'cancelled' "
        "GROUP BY c.reference ORDER BY c.reference",
        (start.isoformat(), end.isoformat()),
    )
    return [
        CoverRow(
            client_reference=str(row["client_reference"]),
            scheduled=int(str(row["scheduled"])),
            covered=int(str(row["covered"])),
            completed=int(str(row["completed"])),
            missed=int(str(row["missed"])),
        )
        for row in rows
    ]


def missed(database: Database, *, start: date, end: date) -> list[MissedVisit]:
    """Every missed visit in the window, with its recorded reason."""
    _validate(start, end)
    rows = visit_store.between(database, start=start, end=end, states=[VisitState.MISSED])
    result: list[MissedVisit] = []
    for visit in rows:
        client = party_store.get_client(database, visit.client_id)
        result.append(
            MissedVisit(
                visit_id=visit.id,
                client_reference=client.reference,
                visit_date=visit.visit_date,
                window=visit.window,
                reason=visit.outcome_note or "no reason recorded",
            )
        )
    return result


def utilisation(database: Database, *, start: date, end: date) -> list[UtilisationRow]:
    """Delivered minutes per carer over the weeks the window covers."""
    _validate(start, end)
    weeks = _weeks_in(start, end)
    completed = visit_store.completed_between(database, start=start, end=end)
    delivered: dict[str, tuple[int, int]] = {}
    for visit in completed:
        if visit.carer_id is None:
            continue
        minutes, count = delivered.get(visit.carer_id, (0, 0))
        minutes += (
            visit.minutes_delivered
            if visit.minutes_delivered is not None
            else (visit.duration_minutes)
        )
        delivered[visit.carer_id] = (minutes, count + 1)
    rows: list[UtilisationRow] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        minutes, count = delivered.get(carer.id, (0, 0))
        rows.append(
            UtilisationRow(
                carer_reference=carer.reference,
                contracted_minutes=carer.contracted_minutes_per_week * weeks,
                delivered_minutes=minutes,
                visits=count,
            )
        )
    return rows


def _weeks_in(start: date, end: date) -> int:
    """Whole or partial weeks the window touches, counted as distinct weeks."""
    first = week_bounds(start)[0]
    last = week_bounds(end)[0]
    return ((last - first).days // 7) + 1


@dataclass(frozen=True, slots=True)
class ReviewDue:
    """A care plan whose review date has arrived."""

    client_reference: str
    plan_version: int
    review_due_on: date
    days_overdue: int


def reviews_due(database: Database, *, as_of: date) -> list[ReviewDue]:
    """Active plans whose review date has passed, most overdue first."""
    rows = plan_store.plans_due_for_review(database, as_of=as_of)
    due: list[ReviewDue] = []
    for plan in rows:
        if plan.review_due_on is None:
            continue
        client = party_store.get_client(database, plan.client_id)
        due.append(
            ReviewDue(
                client_reference=client.reference,
                plan_version=plan.version,
                review_due_on=plan.review_due_on,
                days_overdue=(as_of - plan.review_due_on).days,
            )
        )
    due.sort(key=lambda row: (-row.days_overdue, row.client_reference))
    return due


def lateness(database: Database, *, start: date, end: date, zone: tzinfo = UTC) -> list[LateStart]:
    """Visits that started after their window closed, worst first.

    A visit started late is not a missed visit: the care happened. It is the
    number that tells a coordinator whether the morning round is realistic,
    which is why it is reported beside the window it overran rather than as a
    count of bad carers. A missed or cancelled visit is left out even if a start
    was recorded against it, because it is already in the missed report.
    """
    _validate(start, end)
    rows = database.query_all(
        "SELECT v.id, c.reference AS client_reference, "
        "  ca.reference AS carer_reference, v.visit_date, v.window_start_minute, "
        "  v.window_end_minute, v.started_at "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "  LEFT JOIN carers ca ON ca.id = v.carer_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.started_at IS NOT NULL "
        "  AND v.state NOT IN ('missed', 'cancelled') "
        "ORDER BY v.visit_date, v.window_start_minute",
        (start.isoformat(), end.isoformat()),
    )
    result: list[LateStart] = []
    for row in rows:
        started = instant(str(row["started_at"]), column="started_at")
        local = started.astimezone(zone)
        started_minute = local.hour * 60 + local.minute
        window_end = int(str(row["window_end_minute"]))
        if started_minute <= window_end:
            continue
        result.append(
            LateStart(
                visit_id=str(row["id"]),
                client_reference=str(row["client_reference"]),
                carer_reference=""
                if row["carer_reference"] is None
                else str(row["carer_reference"]),
                visit_date=day(str(row["visit_date"]), column="visit_date"),
                window=_window_of(row),
                started_at_minute=started_minute,
                late_minutes=started_minute - window_end,
            )
        )
    result.sort(key=lambda late: (-late.late_minutes, late.visit_date))
    return result


def without_notes(database: Database, *, start: date, end: date) -> list[UnnotedVisit]:
    """Completed visits with no note written about them, oldest first.

    A visit record says the care happened and how long it took. The note says
    what it was like, and that is the part an inspection reads. This is the list
    of visits where the second half is missing, which is a gap in the record
    rather than a judgement about the carer.
    """
    _validate(start, end)
    rows = database.query_all(
        "SELECT v.id, c.reference AS client_reference, "
        "  ca.reference AS carer_reference, v.visit_date, v.window_start_minute, "
        "  v.window_end_minute, v.minutes_delivered "
        "FROM visits v JOIN clients c ON c.id = v.client_id "
        "  LEFT JOIN carers ca ON ca.id = v.carer_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state = 'completed' "
        "  AND NOT EXISTS (SELECT 1 FROM visit_notes n WHERE n.visit_id = v.id) "
        "ORDER BY v.visit_date, v.window_start_minute",
        (start.isoformat(), end.isoformat()),
    )
    return [
        UnnotedVisit(
            visit_id=str(row["id"]),
            client_reference=str(row["client_reference"]),
            carer_reference=_carer_of(row),
            visit_date=day(str(row["visit_date"]), column="visit_date"),
            window=_window_of(row),
            minutes_delivered=0
            if row["minutes_delivered"] is None
            else int(str(row["minutes_delivered"])),
        )
        for row in rows
    ]


def access_gaps(database: Database) -> list[ClientGap]:
    """Active clients a carer could arrive at without a door note or a number.

    Both gaps are the same failure at the door, so they are one page: a client
    with no note is a carer ringing the office, and a client with no emergency
    contact is an office with nobody to ring.
    """
    gaps: list[ClientGap] = []
    for client in party_store.list_clients(database, status=ClientStatus.ACTIVE):
        emergency = contact_store.for_client(database, client.id)
        has_access = bool(client.access_notes.strip())
        has_emergency = any(contact.is_emergency for contact in emergency)
        if has_access and has_emergency:
            continue
        gaps.append(
            ClientGap(
                client_reference=client.reference,
                name=client.name,
                has_access=has_access,
                has_emergency=has_emergency,
            )
        )
    return gaps
