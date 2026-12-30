"""A funder's statement: what was claimed, what was credited, what was paid.

The agency's own balance is a single number per invoice, but a funder's finance
team asks a different question: over this quarter, what did you invoice us,
what did you credit, what did we pay, and what do we still owe. That is a
running account, and it has to start from a real opening balance rather than
from zero, or every statement after the first one lies.

Rows are ordered by the day they happened, and on one day the order is fixed:
claims first, then credits, then money received. That is the order in which the
numbers make sense to read, and it is stable between runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.parties import require_funder
from rotessa.errors import InputError
from rotessa.store import billing_reports, ledger
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database

KIND_INVOICE = "invoice"
KIND_CREDIT = "credit"
KIND_PAYMENT = "payment"
KIND_REFUND = "refund"
KIND_VOID = "void"
KIND_WRITE_OFF = "written_off"


@dataclass(frozen=True, slots=True)
class StatementLine:
    """One movement on a funder's account."""

    on: date
    kind: str
    reference: str
    detail: str
    amount_cents: int
    balance_cents: int


@dataclass(frozen=True, slots=True)
class Statement:
    """A funder's account over a period, with the balance it started from."""

    funder_reference: str
    funder_name: str
    period_start: date
    period_end: date
    opening_cents: int
    lines: tuple[StatementLine, ...]
    #: Money the funder is holding back on an argument. It is not a movement:
    #: nothing was conceded and nothing was paid, so the balance is unchanged.
    #: It is reported beside the balance because a finance team reading the
    #: statement asks which part of it is waiting on them.
    in_query_cents: int = 0
    notices: tuple[str, ...] = ()

    @property
    def closing_cents(self) -> int:
        return self.lines[-1].balance_cents if self.lines else self.opening_cents

    @property
    def invoiced_cents(self) -> int:
        return sum(line.amount_cents for line in self.lines if line.kind == KIND_INVOICE)

    @property
    def credited_cents(self) -> int:
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_CREDIT)

    @property
    def paid_cents(self) -> int:
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_PAYMENT)

    @property
    def refunded_cents(self) -> int:
        return sum(line.amount_cents for line in self.lines if line.kind == KIND_REFUND)

    @property
    def voided_cents(self) -> int:
        """What was withdrawn, as a positive figure."""
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_VOID)

    @property
    def written_off_cents(self) -> int:
        return -sum(line.amount_cents for line in self.lines if line.kind == KIND_WRITE_OFF)


def for_funder(database: Database, *, funder_reference: str, start: date, end: date) -> Statement:
    """Build the statement for one funder over a period."""
    if end < start:
        raise InputError(
            "the statement period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    funder = require_funder(database, funder_reference)
    opening = 0
    balance = 0
    lines: list[StatementLine] = []
    for row in ledger.movements(database, end=end, funder_reference=funder.reference):
        on = date.fromisoformat(row["day_on"])
        balance += row["amount"]
        if on < start:
            opening = balance
            continue
        lines.append(
            StatementLine(
                on=on,
                kind=row["kind"],
                reference=row["number"],
                detail=row["detail"],
                amount_cents=row["amount"],
                balance_cents=balance,
            )
        )
    in_query = 0
    notices: list[str] = []
    for invoice in billing_reports.invoices_for_funder(database, funder.id):
        if invoice.issued_on is None or invoice.issued_on > end:
            continue
        if invoice.voided_on is None and invoice.void_notice:
            notices.append(f"{invoice.number}: {invoice.void_notice}")
        for dispute in dispute_store.for_invoice(database, invoice.id):
            if start <= dispute.opened_on <= end and (
                dispute.resolved_on is None or dispute.resolved_on > end
            ):
                in_query += dispute.amount_cents
    return Statement(
        funder_reference=funder.reference,
        funder_name=funder.name,
        period_start=start,
        period_end=end,
        opening_cents=opening,
        lines=tuple(lines),
        in_query_cents=in_query,
        notices=tuple(notices),
    )
