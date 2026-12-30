"""How much of the wage bill one carer carries.

The carer cost report says what each carer costs an hour and the pay mix report splits the run
between employed staff and bank. Neither says how concentrated the wage bill is: an agency
where one carer takes a fifth of the pay is an agency with a rota that stops if she leaves,
and that is a risk the payroll total hides.

The figure is read from the live pay lines of the window, so it is what the agency actually
paid for the periods inside it, not what a rota planned.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerPay:
    """One carer's pay in the window."""

    carer_reference: str
    carer_name: str
    lines: int
    minutes: int
    amount_cents: int


@dataclass(frozen=True, slots=True)
class PayConcentration:
    """A window's wage bill by carer, the largest first."""

    carers: tuple[CarerPay, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.carers)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.carers)

    def share_bp(self, carer: CarerPay) -> int:
        """The share of the window's pay this carer took, in basis points."""
        if self.amount_cents == 0:
            return 0
        return round(carer.amount_cents * 10_000 / self.amount_cents)


def pay_concentration(database: Database, *, start: date, end: date) -> PayConcentration:
    """The pay of each carer in the window, the largest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    for line in pay_line_store.pay_movements(database, start=start, end=end):
        entry = counted.setdefault(line.carer_id, [0, 0, 0])
        entry[0] += int(line.kind == "run")
        entry[1] += line.minutes
        entry[2] += line.amount_cents
    rows: list[CarerPay] = []
    for carer_id, (lines, minutes, amount) in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerPay(
                carer_reference=carer.reference,
                carer_name=carer.name,
                lines=lines,
                minutes=minutes,
                amount_cents=amount,
            )
        )
    return PayConcentration(
        carers=tuple(sorted(rows, key=lambda row: (-row.amount_cents, row.carer_reference)))
    )
