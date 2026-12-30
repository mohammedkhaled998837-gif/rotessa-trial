"""One contract's history, with its rate and its terms on the same axis.

A rate change and a renegotiation are different records in different tables, and they answer
the same question between them: is this contract being kept up to date? A rate that has moved
twice while the floor has not moved at all, or terms rewritten without the price following, is
visible the moment the two are read in one list and invisible while they are read apart.

The timeline is a read. Each entry carries the day it took effect and what it changed, oldest
first, so the last line is the contract as it stands.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import parties
from rotessa.store import pricing
from rotessa.store import rates as rate_store
from rotessa.store import terms as term_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TimelineEntry:
    """One dated change to a contract."""

    day: date
    kind: str
    detail: str


@dataclass(frozen=True, slots=True)
class ContractTimeline:
    """A contract's changes, oldest first, and what each side last moved."""

    funder_reference: str
    funder_name: str
    entries: tuple[TimelineEntry, ...]

    @property
    def last_rate_day(self) -> date | None:
        days = [entry.day for entry in self.entries if entry.kind == "rate"]
        return max(days) if days else None

    @property
    def last_terms_day(self) -> date | None:
        days = [entry.day for entry in self.entries if entry.kind in ("terms", "cap", "retention")]
        return max(days) if days else None

    @property
    def stale_side(self) -> str | None:
        """Which side has not moved while the other has, or None when neither lags."""
        rate_day, terms_day = self.last_rate_day, self.last_terms_day
        if rate_day is None or terms_day is None:
            return None
        if rate_day > terms_day:
            return "terms"
        if terms_day > rate_day:
            return "rate"
        return None


def contract_timeline(database: Database, *, funder_reference: str) -> ContractTimeline:
    """Every dated change to one contract, rate and terms together."""
    funder = parties.require_funder(database, funder_reference)
    entries = []
    for rate in rate_store.schedule_for(
        database, rate_store.FUNDER_SCHEDULE, funder.id, rate_store.funder_rate
    ):
        entries.append(
            TimelineEntry(
                day=rate.effective_from,
                kind="rate",
                detail=f"{rate.hourly_rate_cents / 100:.2f} an hour"
                + (f" ({rate.note})" if rate.note else ""),
            )
        )
    for terms in term_store.for_funder(database, funder.id):
        entries.append(
            TimelineEntry(
                day=terms.effective_from,
                kind="terms",
                detail=f"floor {terms.minimum_weekly_minutes} minutes a week, "
                f"{terms.notice_days} days notice, {terms.uplift_bp / 100:.2f}% uplift"
                + (f" ({terms.note})" if terms.note else ""),
            )
        )
    for change in pricing.changes(database, funder.id):
        value = change["value"]
        if change["term"] == "retention":
            detail = f"{value / 100:.2f}% retained"
        else:
            detail = "unlimited" if value is None else f"{value} minutes per client per week"
        if change["migrated"]:
            detail += " (observed at migration, earlier history unknown)"
        entries.append(
            TimelineEntry(
                day=date.fromisoformat(change["effective_from"]), kind=change["term"], detail=detail
            )
        )
    entries.sort(key=lambda entry: (entry.day, entry.kind))
    return ContractTimeline(
        funder_reference=funder.reference,
        funder_name=funder.name,
        entries=tuple(entries),
    )
