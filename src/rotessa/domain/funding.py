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
from rotessa.domain.invoice_history_rates import legacy_days
from rotessa.domain.timeframe import week_bounds
from rotessa.money import apply_rate_bp, round_half_away
from rotessa.store import invoice_visits, pricing
from rotessa.store import parties as party_store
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
    funded_minutes: int
    unfunded_minutes: int
    rate_cents: int
    allocations: tuple[AllocatedVisit, ...]

    @property
    def visits(self) -> int:
        return sum(item.funded_minutes > 0 for item in self.allocations)

    @property
    def unfunded_visits(self) -> int:
        return sum(item.unfunded_minutes > 0 for item in self.allocations)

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
    notices: list[str] | None = None,
) -> list[AllocatedVisit]:
    """Reserve live claims first. Unbilled deliveries keep chronological priority."""
    wanted = {v.id for v in visits}
    result: list[AllocatedVisit] = []
    for client_id, (start, end) in sorted(
        {(v.client_id, week_bounds(v.visit_date)) for v in visits}
    ):
        client = party_store.get_client(database, client_id)
        periods: list[tuple[date, date]] = []
        reserved: dict[str, int] = {}
        for bill in invoice_visits.live(database, client.reference, start, end):
            first, last = (
                date.fromisoformat(bill["period_start"]),
                date.fromisoformat(bill["period_end"]),
            )
            periods.append((first, last))
            rows = invoice_visits.detail(database, bill["id"], client_id)
            if rows:
                held = sum(
                    r["funded"]
                    for r in rows
                    if start.isoformat() <= r["visit_date"] <= end.isoformat()
                )
            elif start <= first and last <= end:
                held = bill["billed"]
            else:
                days = legacy_days(database, bill["id"], client_id, first, bill["billed"])
                if days is None:
                    raise RuleError(f"{bill['number']}: weekly funded minutes not recorded")
                held = sum(m for day, m in days.items() if start <= day <= end)
            if held:
                reserved[bill["number"]] = held
        last_wanted = max(v.visit_date for v in visits)
        used = sum(reserved.values())
        excess = 0
        for visit in visit_store.completed_between(database, start=start, end=end, latest=True):
            day = visit.visit_date
            if (
                day > last_wanted
                or visit.client_id != client_id
                or any(a <= day <= b for a, b in periods)
            ):
                continue
            minutes = delivered_minutes(visit)
            cap = cap_per_week if cap_on is None else cap_on(day)
            funded = minutes if cap is None else min(minutes, max(0, cap - used))
            used += funded
            if visit.id in wanted:
                result.append(AllocatedVisit(visit, funded, minutes - funded))
                excess += minutes - funded
        if notices is not None and reserved and excess:
            held_by = ", ".join(f"{number} holds {amount}" for number, amount in reserved.items())
            notices.append(
                f"{client.reference} week of {start}: {held_by} funded minutes, "
                f"leaving {excess} minutes unfunded on this invoice"
            )
    return result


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
    completed = visit_store.completed_between(
        database, start=period_start, end=period_end, latest=True
    )
    by_client: dict[str, list[Visit]] = {}
    for visit in completed:
        by_client.setdefault(visit.client_id, []).append(visit)
    lines: list[tuple[ClientBilling, int]] = []
    notices: list[str] = []
    subtotal = minutes_billed = 0
    for client_id, visits in sorted(by_client.items()):
        client = party_store.get_client(database, client_id)
        if client.funder_id != funder.id:
            continue
        allocated = allocate_across_weeks(
            database, visits, cap_per_week=None, cap_on=terms.cap_on, notices=notices
        )
        groups: dict[int, list[AllocatedVisit]] = {}
        for item in allocated:
            rate = rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                item.visit.visit_date,
                fallback_cents=funder.hourly_rate_cents,
            )
            groups.setdefault(rate, []).append(item)
        for rate, group in groups.items():
            funded = amount = 0
            for item in group:
                # Attribute the line's rounded cents to their own tax and retention days.
                day = item.visit.visit_date
                funded += item.funded_minutes
                running = charge_for(funded, rate)
                charges[day] = charges.get(day, 0) + running - amount
                amount = running
            unfunded = sum(item.unfunded_minutes for item in group)
            if funded or unfunded:
                lines.append(
                    (
                        ClientBilling(client.reference, funded, unfunded, rate, tuple(group)),
                        amount,
                    )
                )
                subtotal += amount
                minutes_billed += funded
    terms = replace(terms, notice=" ".join(notices), by_rate=True)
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
