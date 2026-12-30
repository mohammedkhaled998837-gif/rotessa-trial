"""One invoice's own history: everything that changed what it asks for, in order.

An invoice is read twice in its life. The first time is to see what is owed now,
which is what ``invoice show`` answers. The second is months later, when somebody
asks why the figure moved: the funder queried a line, a credit was agreed, two
payments arrived, part of it was written off. That is a list of dated movements with
a balance after each one, and it has to end where the invoice now stands or the
history is not worth reading.

A chase is not a movement: it asks for money rather than changing the claim, so it
belongs with the reminders and not here. A dispute is not one either, for the same
reason it stays out of the debt ledger: it holds money without changing the claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import ledger
from rotessa.store.database import Database

KIND_ISSUED = "issued"
KIND_CREDIT = "credit"
KIND_PAYMENT = "payment"
KIND_REFUND = "refund"
KIND_WRITTEN_OFF = "written_off"


@dataclass(frozen=True, slots=True)
class HistoryLine:
    """One movement on an invoice, with the balance it left behind."""

    on: date
    kind: str
    description: str
    amount_cents: int
    balance_cents: int


def _payment_description(method: object, reference: str | None) -> str:
    described = str(method).replace("_", " ")
    return f"{described} ({reference})" if reference else described


def invoice_history(database: Database, number: str) -> list[HistoryLine]:
    """Every movement on one invoice, oldest first, with the balance after each.

    A draft has no history: nothing has been asked for yet, so there is nothing to
    explain. An invoice that has been issued starts with the claim itself, which is
    the figure every later movement is measured against.
    """
    invoice = billing_store.find_invoice(database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    if invoice.issued_on is None:
        return []
    running = 0
    lines: list[HistoryLine] = []
    for row in ledger.movements(database, invoice_id=invoice.id):
        kind = row["kind"]
        description = row["detail"]
        if kind == "invoice":
            kind = KIND_ISSUED
            description = f"issued to {row['funder']}"
        elif kind == "payment":
            method = row["method"]
            description = _payment_description(
                method, description if description != method else None
            )
        running += row["amount"]
        lines.append(
            HistoryLine(
                on=date.fromisoformat(row["day_on"]),
                kind=kind,
                description=description,
                amount_cents=row["amount"],
                balance_cents=running,
            )
        )
    return lines
