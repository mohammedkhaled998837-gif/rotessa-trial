"""Invoices, payments, credits, pay lines and the parties that owe them."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rotessa.specs.enums import (
    FunderStatus,
    InvoiceState,
    PaymentMethod,
    ReminderChannel,
)


@dataclass(frozen=True, slots=True)
class Funder:
    id: str
    reference: str
    name: str
    hourly_rate_cents: int
    funded_minutes_per_week: int | None
    payment_terms_days: int
    status: FunderStatus
    #: What this funder may owe before a new invoice is refused. Zero is no limit.
    arrears_limit_cents: int
    #: The share of each invoice this funder keeps back until the period closes,
    #: in basis points. Zero means nothing is retained.
    retained_bp: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class FunderRate:
    """One rate, and the first day it applies to."""

    id: str
    funder_id: str
    effective_from: date
    hourly_rate_cents: int
    note: str
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class CarerRate:
    """One pay rate, and the first day it applies to."""

    id: str
    carer_id: str
    effective_from: date
    pay_rate_cents: int
    note: str
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Invoice:
    id: str
    number: str
    funder_id: str
    period_start: date
    period_end: date
    state: InvoiceState
    issued_on: date | None
    due_on: date | None
    minutes_billed: int
    subtotal_cents: int
    tax_cents: int
    total_cents: int
    credited_cents: int
    #: What the funder kept back under the contract, already taken off the total.
    retained_cents: int
    created_at: datetime
    updated_at: datetime
    voided_on: date | None = None

    @property
    def void_notice(self) -> str:
        if self.state is not InvoiceState.VOID:
            return ""
        if self.voided_on is None:
            return "day of void not recorded"
        return f"voided {self.voided_on.isoformat()}"


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    id: str
    invoice_id: str
    position: int
    client_reference: str
    description: str
    visits: int
    minutes: int
    rate_cents: int
    amount_cents: int
    funded: bool


@dataclass(frozen=True, slots=True)
class CreditNote:
    """A reduction of what an invoice asks for, with a reason attached."""

    id: str
    invoice_id: str
    amount_cents: int
    reason: str
    issued_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Refund:
    """Money sent back to a funder, with the reason it went back."""

    id: str
    invoice_id: str
    amount_cents: int
    reason: str
    refunded_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Instalment:
    """One dated part of a schedule a funder agreed to settle an invoice by."""

    id: str
    invoice_id: str
    sequence: int
    amount_cents: int
    due_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class WriteOff:
    """A balance the agency decided not to collect, with the reason it said so."""

    id: str
    invoice_id: str
    amount_cents: int
    reason: str
    written_off_on: date
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class InvoiceDispute:
    """An amount a funder is withholding while they query it.

    It is not a credit: nothing has been conceded. While it is open the money is
    still claimed, and it is not owed either, so it leaves the due figure and
    stays on the invoice.
    """

    id: str
    invoice_id: str
    amount_cents: int
    reason: str
    opened_on: date
    resolved_on: date | None
    outcome: str | None
    note: str | None
    created_at: datetime
    created_by: str


@dataclass(frozen=True, slots=True)
class Payment:
    id: str
    invoice_id: str
    amount_cents: int
    received_on: date
    method: PaymentMethod
    reference: str | None
    actor: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PayLine:
    id: str
    carer_id: str
    period_start: date
    period_end: date
    visits: int
    minutes: int
    amount_cents: int
    created_at: datetime
    created_by: str
    #: Set when the money left the account, which is not the same as a pay run.
    paid_on: date | None = None
    paid_by: str | None = None
    payment_reference: str | None = None
    correction_id: str | None = None
    corrected_on: date | None = None
    visit_id: str | None = None
    rate_cents: int | None = None


@dataclass(frozen=True, slots=True)
class InvoiceReminder:
    """One reminder sent about one unpaid invoice."""

    id: str
    invoice_id: str
    sent_on: date
    channel: ReminderChannel
    note: str
    created_at: datetime
    created_by: str
