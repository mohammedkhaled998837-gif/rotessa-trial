"""Agreeing a funder's contract terms, and reading the floor they set.

A contract carries more than a rate. The funder agrees a floor on the minutes it will
pay for each week, the notice either side owes before the contract ends, and the
uplift the next review carries. Those three numbers are what a week is measured
against, so they are agreed as a dated set and never edited in place: a
renegotiation is a new row, and the terms in force on a day are the latest row that
starts on or before it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.clock import Clock
from rotessa.domain import parties
from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import terms as term_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.terms import FunderTerms


def agree_terms(
    database: Database,
    clock: Clock,
    *,
    funder_reference: str,
    effective_from: date,
    minimum_weekly_minutes: int,
    notice_days: int,
    uplift_bp: int,
    note: str,
    actor: str,
) -> FunderTerms:
    """Record a new dated set of terms for one funder.

    The day has to be free, because two sets of terms starting on the same day would
    make "the terms in force" a coin toss, and the notice period is what the agency
    owes a funder before it stops, so it cannot be negative.
    """
    funder = parties.require_funder(database, funder_reference)
    if minimum_weekly_minutes < 0:
        raise InputError(
            "the weekly floor cannot be negative",
            context={"field": "minimum_minutes", "value": str(minimum_weekly_minutes)},
        )
    if notice_days < 0:
        raise InputError(
            "the notice period cannot be negative",
            context={"field": "notice_days", "value": str(notice_days)},
        )
    for existing in term_store.for_funder(database, funder.id):
        if existing.effective_from == effective_from:
            raise InputError(
                "this funder already has terms starting that day",
                context={"funder": funder.reference, "from": effective_from.isoformat()},
            )
    terms = FunderTerms(
        id=f"trm_{funder.id}_{effective_from.isoformat()}",
        funder_id=funder.id,
        effective_from=effective_from,
        minimum_weekly_minutes=minimum_weekly_minutes,
        notice_days=notice_days,
        uplift_bp=uplift_bp,
        note=note,
        created_at=clock.now(),
        created_by=actor,
    )
    term_store.insert(database, terms)
    return terms


@dataclass(frozen=True, slots=True)
class WeekHeadroom:
    """One funder's week measured against the floor its terms set."""

    funder_reference: str
    week_start: date
    minimum_minutes: int
    delivered_minutes: int

    @property
    def shortfall_minutes(self) -> int:
        return max(0, self.minimum_minutes - self.delivered_minutes)

    @property
    def met(self) -> bool:
        return self.delivered_minutes >= self.minimum_minutes


def week_headroom(database: Database, *, funder_reference: str, week_start: date) -> WeekHeadroom:
    """How much of one week's floor the agency actually delivered for a funder."""
    funder = parties.require_funder(database, funder_reference)
    terms = term_store.terms_on(database, funder.id, week_start)
    if terms is None:
        raise InputError(
            "this funder has no terms agreed for that week",
            context={"funder": funder.reference, "week": week_start.isoformat()},
        )
    week_end = week_start + timedelta(days=6)
    clients = {client.id for client in party_store.list_clients(database, funder_id=funder.id)}
    delivered = 0
    for visit in visit_store.between(database, start=week_start, end=week_end):
        if visit.client_id in clients and visit.minutes_delivered:
            delivered += visit.minutes_delivered
    return WeekHeadroom(
        funder_reference=funder.reference,
        week_start=week_start,
        minimum_minutes=terms.minimum_weekly_minutes,
        delivered_minutes=delivered,
    )


@dataclass(frozen=True, slots=True)
class NoticeWindow:
    """The last day a contract may be ended on, given the notice it carries."""

    funder_reference: str
    terms_from: date
    notice_days: int
    earliest_end: date


def notice_window(database: Database, *, funder_reference: str, from_day: date) -> NoticeWindow:
    """The earliest day the contract could end if notice were served on a given day."""
    funder = parties.require_funder(database, funder_reference)
    terms = term_store.terms_on(database, funder.id, from_day)
    if terms is None:
        raise InputError(
            "this funder has no terms agreed for that day",
            context={"funder": funder.reference, "day": from_day.isoformat()},
        )
    return NoticeWindow(
        funder_reference=funder.reference,
        terms_from=terms.effective_from,
        notice_days=terms.notice_days,
        earliest_end=from_day + timedelta(days=terms.notice_days),
    )
