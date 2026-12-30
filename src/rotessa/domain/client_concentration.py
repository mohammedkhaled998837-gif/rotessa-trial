"""How much of the billing one client carries.

The concentration report asks the same question about a funder, and a funder is a contract: losing
one is a negotiation. A client is a person, and losing one is quieter. A book where a tenth of the
clients carry half the billing loses half its money one discharge at a time.

The money is the invoice lines issued in the window, by the client they name, so the shares add up
to what the window billed rather than to what a particular report happened to include.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientShare:
    """One client's billing and the share of the window it is."""

    client_reference: str
    billed_cents: int
    minutes: int

    def share_bp(self, *, total_cents: int) -> int:
        """The share of the window's billing this client is, in basis points."""
        if total_cents <= 0:
            return 0
        return round(self.billed_cents * 10_000 / total_cents)


@dataclass(frozen=True, slots=True)
class ClientConcentration:
    """Every billed client, the biggest first."""

    rows: tuple[ClientShare, ...]

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.rows)

    @property
    def top_share_bp(self) -> int:
        """The share the biggest client carries."""
        if not self.rows:
            return 0
        return self.rows[0].share_bp(total_cents=self.billed_cents)

    def carrying(self, *, share_bp: int) -> tuple[ClientShare, ...]:
        """The clients whose shares add up to at least a share of the billing, biggest first."""
        carried: list[ClientShare] = []
        running = 0
        for row in self.rows:
            if running >= share_bp:
                break
            carried.append(row)
            running += row.share_bp(total_cents=self.billed_cents)
        return tuple(carried)


def client_concentration(database: Database, *, start: date, end: date) -> ClientConcentration:
    """What each client was billed in the window, the biggest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        ClientShare(
            client_reference=str(line["client"]),
            billed_cents=int(str(line["amount"])),
            minutes=int(str(line["minutes"])),
        )
        for line in billing_reports.billed_lines_by_client(database, start=start, end=end)
    ]
    return ClientConcentration(
        rows=tuple(sorted(rows, key=lambda row: (-row.billed_cents, row.client_reference)))
    )
