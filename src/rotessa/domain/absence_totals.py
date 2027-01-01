"""Spells and days lost by carer, including open spells."""

from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, days_inside
from rotessa.store.absences import spells_with_carers
from rotessa.store.database import Database


@dataclass(slots=True)
class SpellTotals:
    reference: str
    name: str
    spells: int = 0
    days: int = 0


def by_carer(database: Database, *, start: date, end: date) -> list[SpellTotals]:
    check_window(start, end)
    totals: dict[str, SpellTotals] = {}
    for row in spells_with_carers(database, start=start, end=end):
        first = date.fromisoformat(row["starts_on"])
        last = date.fromisoformat(row["ends_on"]) if row["ends_on"] is not None else None
        days = days_inside(first, last, start=start, end=end)
        if days:
            reference = str(row["reference"])
            entry = totals.setdefault(reference, SpellTotals(reference, str(row["name"])))
            entry.spells += 1
            entry.days += days
    return list(totals.values())
