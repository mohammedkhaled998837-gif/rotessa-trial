"""Recover the daily pricing behind a legacy combined line when the evidence agrees."""

from __future__ import annotations

from datetime import date

from rotessa.domain.timeframe import week_bounds
from rotessa.money import round_half_away
from rotessa.store import invoice_visits, parties, pricing, rates
from rotessa.store.database import Database


def legacy_days(
    database: Database, invoice_id: str, client_id: str, start: date, billed: int
) -> dict[date, int] | None:
    terms = pricing.for_invoice(database, invoice_id)
    if not terms or terms.by_rate:
        return None
    used: dict[date, int] = {}
    days: dict[date, int] = {}
    for row in invoice_visits.original_visits(
        database, invoice_id, client_id, week_bounds(start)[0]
    ):
        day = date.fromisoformat(row["visit_date"])
        monday = week_bounds(day)[0]
        spent = used.get(monday, 0)
        cap = terms.cap_on(day)
        minutes = row["minutes"] if cap is None else min(row["minutes"], max(0, cap - spent))
        used[monday] = spent + minutes
        if day >= start:
            days[day] = days.get(day, 0) + minutes
    return days if sum(days.values()) == billed else None


def legacy_charge(
    database: Database, invoice_id: str, client_id: str, funder_id: str, start: date, billed: int
) -> int | None:
    days = legacy_days(database, invoice_id, client_id, start, billed)
    if days is None:
        return None
    funder = parties.get_funder(database, funder_id)
    return sum(
        round_half_away(
            minutes
            * rates.rate_on(
                database,
                rates.FUNDER_SCHEDULE,
                funder_id,
                day,
                fallback_cents=funder.hourly_rate_cents,
            ),
            60,
        )
        for day, minutes in days.items()
    )
