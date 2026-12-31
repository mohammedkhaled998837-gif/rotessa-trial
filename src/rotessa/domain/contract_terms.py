"""What each contract's terms actually are, in one place.

A funder's terms are spread over four places: the rate on the funder, the funded week on the funder,
the retention and arrears limit set through their own commands, and the rate schedule underneath
them all. Nobody reads them together, and a contract is agreed or renewed as a whole.

This is the sheet a renewal meeting needs: every term as it stands today, with the rate that is
actually in force rather than the one the record was created with.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database

#: Every contract is read: a dormant one still has terms somebody agreed to.
FUNDER_LIMIT = 1000


@dataclass(frozen=True, slots=True)
class ContractTerms:
    """One contract's terms as they stand on a day."""

    funder_reference: str
    funder_name: str
    status: str
    hourly_rate_cents: int
    funded_minutes_per_week: int | None
    payment_terms_days: int
    retained_bp: int
    arrears_limit_cents: int

    @property
    def weekly_value_cents(self) -> int | None:
        """What a full funded week is worth, or None when the contract funds no fixed week."""
        if self.funded_minutes_per_week is None:
            return None
        return round_half_away(self.funded_minutes_per_week * self.hourly_rate_cents, 60)


@dataclass(frozen=True, slots=True)
class ContractBook:
    """Every contract's terms, the most valuable week first."""

    as_of: date
    rows: tuple[ContractTerms, ...]

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents or 0 for row in self.rows)


def contract_terms(database: Database, *, as_of: date) -> ContractBook:
    """Every contract's terms, with the rate that is in force on the day."""
    rows = [
        ContractTerms(
            funder_reference=funder.reference,
            funder_name=funder.name,
            status=str(funder.status),
            hourly_rate_cents=rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                as_of,
                fallback_cents=funder.hourly_rate_cents,
            ),
            funded_minutes_per_week=funder.funded_minutes_per_week,
            payment_terms_days=funder.payment_terms_days,
            retained_bp=funder.retained_bp,
            arrears_limit_cents=funder.arrears_limit_cents,
        )
        for funder in party_store.list_funders(database, as_of=as_of)
    ]
    return ContractBook(
        as_of=as_of,
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (-(row.weekly_value_cents or 0), row.funder_reference),
            )
        ),
    )
