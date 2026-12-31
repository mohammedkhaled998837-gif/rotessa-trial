"""What each client brought in.

The concentration report says how much of the billing one funder carries, and the client
cost report says what each client costs in pay. Neither says what each client is worth,
which is the number a contract review starts from: the client who takes the most hours is
not always the one who pays for the office.

Invoice lines follow the care period. Later withdrawals, replacements and credits
affect their own months. A credit with no single client remains unallocated.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientBilling:
    """One client's lines by month of care."""

    client_reference: str
    lines: int
    minutes: int
    amount_cents: int

    @property
    def rate_cents(self) -> int:
        """What the client's care came to an hour, as billed."""
        if self.minutes <= 0:
            return 0
        return (self.amount_cents * 60) // self.minutes


@dataclass(frozen=True, slots=True)
class ClientBillingReport:
    """A window's billing by client, the largest first."""

    clients: tuple[ClientBilling, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.clients)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.clients)


def client_billing(database: Database, *, start: date, end: date) -> ClientBillingReport:
    """What each client was billed by month of care."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    return ClientBillingReport(
        clients=tuple(
            ClientBilling(
                client_reference=str(row["client"]),
                lines=int(str(row["lines"])),
                minutes=int(str(row["minutes"])),
                amount_cents=int(str(row["amount"])),
            )
            for row in billing_reports.billed_lines_by_client(database, start=start, end=end)
        )
    )
