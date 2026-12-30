"""Whole-window covering: assigning, proposing and explaining the choices.

A single visit is placed by ``coverage.assign``; a whole window at once is
covered here, least-choice-first so a hard visit does not lose its only carer
to an easy one placed before it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import Clock
from rotessa.domain.coverage import Candidate, _window, assign, candidates
from rotessa.domain.timeframe import Window, week_bounds
from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class CoverResult:
    """What one covering run managed to place, and what it could not."""

    assigned: tuple[tuple[str, str], ...]
    uncovered: tuple[tuple[str, str, str], ...]


def _ordered_pending(database: Database, *, start: date, end: date) -> list[tuple[int, Visit]]:
    """Unassigned visits in the order that strands the fewest of them.

    Visits with the fewest possible carers go first: a hard visit placed early
    does not lose its only carer to an easy one placed before it.
    """
    ordered: list[tuple[int, Visit]] = []
    for visit in visit_store.unassigned_between(database, start=start, end=end):
        available, _ = candidates(database, visit)
        ordered.append((len(available), visit))
    ordered.sort(key=lambda item: (item[0], item[1].visit_date, item[1].window_start_minute))
    return ordered


def cover(database: Database, clock: Clock, *, start: date, end: date, actor: str) -> CoverResult:
    """Assign every unassigned visit in a window, least choice first.

    Visits with the fewest possible carers go first: that is the order that
    leaves the fewest visits stranded, because a hard visit placed early does
    not lose its only carer to an easy one placed before it.
    """
    options = _ordered_pending(database, start=start, end=end)
    placed: list[tuple[str, str]] = []
    stranded: list[tuple[str, str, str]] = []
    for _, visit in options:
        fresh, refusals = candidates(database, visit)
        if not fresh:
            reason = refusals[0].reason if refusals else "no active carers"
            stranded.append((visit.id, visit.visit_date.isoformat(), reason))
            continue
        chosen = fresh[0].carer
        assign(database, clock, visit_id=visit.id, carer_reference=chosen.reference, actor=actor)
        placed.append((visit.id, chosen.reference))
    return CoverResult(assigned=tuple(placed), uncovered=tuple(stranded))


@dataclass(frozen=True, slots=True)
class Proposal:
    """What the rota would look like if cover ran now, without running it."""

    visit_id: str
    client_reference: str
    visit_date: date
    window: str
    carer_reference: str | None
    minutes_after: int
    reason: str


def _proposal(
    visit: Visit,
    client_reference: str,
    carer_reference: str | None,
    minutes_after: int,
    reason: str,
) -> Proposal:
    return Proposal(
        visit_id=visit.id,
        client_reference=client_reference,
        visit_date=visit.visit_date,
        window=visit.window,
        carer_reference=carer_reference,
        minutes_after=minutes_after,
        reason=reason,
    )


def propose(database: Database, *, start: date, end: date) -> list[Proposal]:
    """Work out the assignments cover would make, and write none of them.

    A coordinator wants to answer "can we cover next week?" before committing
    anything, and a dry run that quietly wrote to the diary would be worse than
    no dry run at all. The simulation keeps its own tally of proposed minutes
    and proposed visits, so two proposals never land on one carer's day twice.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    ordered = _ordered_pending(database, start=start, end=end)
    proposed_minutes: dict[tuple[str, date], int] = {}
    proposed_slots: dict[tuple[str, date], list[Window]] = {}
    proposals: list[Proposal] = []
    for _, visit in ordered:
        available, refusals = candidates(database, visit)
        client = party_store.get_client(database, visit.client_id)
        chosen: Candidate | None = None
        blocked = ""
        for candidate in available:
            week = week_bounds(visit.visit_date)[0]
            key = (candidate.carer.id, week)
            minutes = proposed_minutes.get(key, 0)
            if candidate.minutes_after + minutes > candidate.carer.contracted_minutes_per_week:
                blocked = blocked or "the carers who could take it would exceed their contract"
                continue
            day_key = (candidate.carer.id, visit.visit_date)
            window = _window(visit)
            if any(window.overlaps(taken) for taken in proposed_slots.get(day_key, [])):
                blocked = blocked or "the carers who could take it are already proposed elsewhere"
                continue
            chosen = candidate
            proposed_minutes[key] = minutes + visit.duration_minutes
            proposed_slots.setdefault(day_key, []).append(window)
            break
        if chosen is None:
            reason = blocked or (refusals[0].reason if refusals else "no active carers")
            proposals.append(_proposal(visit, client.reference, None, 0, reason))
            continue
        week = week_bounds(visit.visit_date)[0]
        total = proposed_minutes[(chosen.carer.id, week)]
        minutes_after = chosen.minutes_after + total - visit.duration_minutes
        proposals.append(
            _proposal(visit, client.reference, chosen.carer.reference, minutes_after, "")
        )
    return proposals


@dataclass(frozen=True, slots=True)
class Alternative:
    """One carer considered for a visit, and the verdict on them."""

    carer_reference: str
    can_take: bool
    reason: str
    minutes_after: int


def alternatives(database: Database, visit: Visit) -> list[Alternative]:
    """Every active carer with the verdict on this visit, able ones first.

    A coordinator on the phone needs the refusals as much as the options: "why
    can't Nadia do Tuesday?" is the question that follows "who can?".
    """
    available, refusals = candidates(database, visit)
    rows = [
        Alternative(
            carer_reference=candidate.carer.reference,
            can_take=True,
            reason="",
            minutes_after=candidate.minutes_after,
        )
        for candidate in available
    ]
    rows.extend(
        Alternative(
            carer_reference=refusal.carer_reference,
            can_take=False,
            reason=refusal.reason,
            minutes_after=0,
        )
        for refusal in refusals
    )
    return rows
