"""The funding cap, and what a minute of care is worth.

A funder agrees to fund a number of minutes per client per week. Minutes beyond
the cap are still care that happened, so they appear on the invoice at zero
value and on the report as unfunded: trimming them would hide care the agency
paid for and cannot recover.

Money is computed once per line from minutes at an hourly rate, rounding half
away from zero, so a line and its total can never disagree.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

from rotessa.domain import parties
from rotessa.domain.base import InputError, RuleError
from rotessa.domain.timeframe import week_bounds
from rotessa.money import apply_rate_bp, round_half_away
from rotessa.store import parties as party_store
from rotessa.store import pricing
from rotessa.store import rates as rate_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Funder, Visit

MINUTES_PER_HOUR = 60


def charge_for(minutes: int, hourly_rate_cents: int) -> int:
    """What a number of minutes costs at an hourly rate, rounded once."""
    if minutes < 0:
        raise InputError("minutes cannot be negative", context={"minutes": str(minutes)})
    if hourly_rate_cents < 0:
        raise InputError("rate cannot be negative", context={"rate": str(hourly_rate_cents)})
    return round_half_away(minutes * hourly_rate_cents, MINUTES_PER_HOUR)


def effective_rate(minutes: int, amount_cents: int, *, fallback_cents: int) -> int:
    """The hourly rate a line actually charged, given what the line is worth.

    A line is priced day by day at the rate in force on each day, so it has no
    single rate to copy from the funder. The rate it reports is therefore the one
    its own amount works out to, and the amount stays the authority: a line whose
    rate and amount disagreed would be an invoice nobody could reconcile.
    """
    if minutes <= 0:
        return fallback_cents
    rate = round_half_away(amount_cents * MINUTES_PER_HOUR, minutes)
    return max(1, rate)


@dataclass(frozen=True, slots=True)
class ClientBilling:
    """One client's completed work in a period, split by what is funded."""

    client_reference: str
    visits: int
    funded_minutes: int
    unfunded_minutes: int

    @property
    def total_minutes(self) -> int:
        return self.funded_minutes + self.unfunded_minutes


@dataclass(frozen=True, slots=True)
class InvoiceDraft:
    """The contents of an invoice before it is stored."""

    lines: tuple[tuple[ClientBilling, int], ...]
    subtotal_cents: int
    tax_cents: int
    total_cents: int
    minutes_billed: int
    retained_cents: int
    terms: pricing.Pricing


def delivered_minutes(visit: Visit) -> int:
    """The minutes a completed visit actually delivered."""
    if visit.state.value != "completed":
        raise RuleError(
            "only a completed visit has delivered minutes",
            context={"visit_id": visit.id, "state": str(visit.state)},
        )
    return (
        visit.minutes_delivered if visit.minutes_delivered is not None else (visit.duration_minutes)
    )


@dataclass(frozen=True, slots=True)
class AllocatedVisit:
    """One completed visit with the part of it the funder will pay for."""

    visit: Visit
    funded_minutes: int
    unfunded_minutes: int

    @property
    def delivered_minutes(self) -> int:
        return self.funded_minutes + self.unfunded_minutes


def allocate(
    visits: list[Visit],
    *,
    cap_per_week: int | None,
    cap_on: Callable[[date], int | None] | None = None,
) -> list[AllocatedVisit]:
    """Split delivered minutes into funded and unfunded, week by week.

    The cap is weekly, so it is applied per week rather than to the period
    total: a quiet week cannot lend its unused minutes to a busy one. Within a
    week the cap is spent in the order the care was delivered, so the earliest
    visits are the funded ones and the answer does not depend on the order rows
    come back in.
    """
    spent: dict[tuple[date, date], int] = {}
    allocated: list[AllocatedVisit] = []
    for visit in sorted(visits, key=lambda item: (item.visit_date, item.window_start_minute)):
        minutes = delivered_minutes(visit)
        key = week_bounds(visit.visit_date)
        used = spent.get(key, 0)
        cap = cap_per_week if cap_on is None else cap_on(visit.visit_date)
        funded = minutes if cap is None else min(minutes, max(0, cap - used))
        spent[key] = used + funded
        allocated.append(
            AllocatedVisit(
                visit=visit,
                funded_minutes=funded,
                unfunded_minutes=minutes - funded,
            )
        )
    return allocated


def allocate_across_weeks(
    database: Database,
    visits: list[Visit],
    *,
    cap_per_week: int | None,
    cap_on: Callable[[date], int | None] | None = None,
) -> list[AllocatedVisit]:
    """Allocate the weekly cap over each week's whole delivery, then keep this period's visits.

    A week does not stop at a period boundary: a week that runs 30 March to 5 April has three
    visits in it, and a funder's cap is a cap on the week. Allocating inside the invoice instead
    gave each invoice its own cap, so the same week was funded twice and the agency billed for
    minutes the contract says nobody pays for.
    """
    wanted = {visit.id for visit in visits}
    if not visits:
        return []
    allocated: list[AllocatedVisit] = []
    max_day = max(v.visit_date for v in visits)
    for client_id in sorted({visit.client_id for visit in visits}):
        weeks = sorted(
            {week_bounds(visit.visit_date) for visit in visits if visit.client_id == client_id}
        )
        for week_start, week_end in weeks:
            whole_week = [
                visit
                for visit in visit_store.completed_between(database, start=week_start, end=week_end)
                if visit.client_id == client_id and visit.visit_date <= max_day
            ]
            for item in allocate(whole_week, cap_per_week=cap_per_week, cap_on=cap_on):
                if item.visit.id in wanted:
                    allocated.append(item)
    return sorted(
        allocated, key=lambda item: (item.visit.visit_date, item.visit.window_start_minute)
    )


def _funded_split(visits: list[Visit], *, cap_per_week: int | None) -> tuple[int, int]:
    """The funded and unfunded minute totals for a set of visits."""
    allocated = allocate(visits, cap_per_week=cap_per_week)
    funded = sum(item.funded_minutes for item in allocated)
    return funded, sum(item.unfunded_minutes for item in allocated)


def priced_at_scheduled_rates(
    database: Database, funder: Funder, allocated: list[AllocatedVisit]
) -> int:
    """What the funded part of these visits is worth, at each day's own rate.

    A rate change mid-period splits the money by delivery day, so a visit from
    before the change is never repriced by the rate that came after it.
    """
    return sum(_charges_by_day(database, funder, allocated).values())


def _charges_by_day(
    database: Database, funder: Funder, allocated: list[AllocatedVisit]
) -> dict[date, int]:
    by_day: dict[date, int] = {}
    for item in allocated:
        by_day[item.visit.visit_date] = by_day.get(item.visit.visit_date, 0) + item.funded_minutes
    charges: dict[date, int] = {}
    for day_on, minutes in sorted(by_day.items()):
        rate = rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            funder.id,
            day_on,
            fallback_cents=funder.hourly_rate_cents,
        )
        charges[day_on] = charge_for(minutes, rate)
    return charges


def _invoice_terms(
    database: Database,
    funder: Funder,
    start: date,
    end: date,
    tax_bp: int | None,
    tax_reason: str | None,
    description: str | None,
) -> pricing.Pricing:
    previous = pricing.last_withdrawn(database, funder.id, start, end)
    if previous is None:
        terms = pricing.for_period(database, funder, start, end, cap_start=week_bounds(start)[0])
    else:
        saved = pricing.for_invoice(database, previous["id"])
        if saved is None:
            raise RuleError(
                f"{previous['number']}: original pricing terms not recorded",
                hint="check the original agreement before correcting a legacy invoice",
            )
        terms = replace(saved, replaces_id=previous["id"], replaces_number=previous["number"])
    if tax_reason is not None and (tax_bp is None or not tax_reason.strip()):
        raise InputError("a tax reason requires a manual tax rate and a nonblank reason")
    if tax_bp is not None:
        if not 0 <= tax_bp <= 100_000:
            raise InputError("tax must be between 0 and 100000 basis points")
        terms = replace(
            terms,
            tax=((start.isoformat(), tax_bp),),
            tax_reason=(tax_reason or "manual tax override").strip(),
        )
    if description is not None:
        terms = replace(terms, description=description.strip())
    return terms


def _share(charges: dict[date, int], rate_on: Callable[[date], int]) -> int:
    """Round once for each distinct percentage across all the funder's lines."""
    bases: dict[int, int] = {}
    for day, cents in charges.items():
        rate = rate_on(day)
        bases[rate] = bases.get(rate, 0) + cents
    return sum(apply_rate_bp(cents, rate) for rate, cents in bases.items())


def draft_for_funder(
    database: Database,
    *,
    funder_reference: str,
    period_start: date,
    period_end: date,
    tax_bp: int | None = None,
    tax_reason: str | None = None,
    description: str | None = None,
) -> InvoiceDraft:
    """Price every client's completed visits for one funder and period."""
    if period_end < period_start:
        raise InputError(
            "the invoice period ends before it starts",
            context={"start": period_start.isoformat(), "end": period_end.isoformat()},
        )
    funder = parties.require_funder(database, funder_reference)
    terms = _invoice_terms(
        database, funder, period_start, period_end, tax_bp, tax_reason, description
    )
    charges: dict[date, int] = {}
    completed = visit_store.completed_between(database, start=period_start, end=period_end)
    by_client: dict[str, list[Visit]] = {}
    for visit in completed:
        by_client.setdefault(visit.client_id, []).append(visit)
    lines: list[tuple[ClientBilling, int]] = []
    subtotal = 0
    minutes_billed = 0
    for client_id, visits in sorted(by_client.items()):
        client = party_store.get_client(database, client_id)
        if client.funder_id != funder.id:
            continue
        allocated = allocate_across_weeks(database, visits, cap_per_week=None, cap_on=terms.cap_on)
        funded = sum(item.funded_minutes for item in allocated)
        unfunded = sum(item.unfunded_minutes for item in allocated)
        daily = _charges_by_day(database, funder, allocated)
        amount = sum(daily.values())
        for day, cents in daily.items():
            charges[day] = charges.get(day, 0) + cents
        if funded == 0 and unfunded == 0:
            continue
        lines.append(
            (
                ClientBilling(
                    client_reference=client.reference,
                    visits=len(visits),
                    funded_minutes=funded,
                    unfunded_minutes=unfunded,
                ),
                amount,
            )
        )
        subtotal += amount
        minutes_billed += funded
    tax = _share(charges, terms.tax_on)
    return InvoiceDraft(
        lines=tuple(lines),
        subtotal_cents=subtotal,
        tax_cents=tax,
        total_cents=subtotal + tax,
        minutes_billed=minutes_billed,
        retained_cents=_share(charges, terms.retention_on),
        terms=terms,
    )
