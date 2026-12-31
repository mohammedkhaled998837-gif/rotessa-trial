"""Invoices, payments, credit notes and statements."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing, money, table
from rotessa.domain.money_reports import OpenDispute
from rotessa.domain.payments import Allocation
from rotessa.domain.statement import Statement
from rotessa.domain.tax_share import tax_after_credits
from rotessa.store.pricing import Pricing
from rotessa.store.records import (
    CreditNote,
    Invoice,
    InvoiceDispute,
    InvoiceLine,
    InvoiceReminder,
    Payment,
)


def invoice_payload(
    invoice: Invoice,
    lines: Sequence[InvoiceLine],
    payments: Sequence[Payment],
    *,
    disputed_cents: int = 0,
    due_cents: int = 0,
    written_off_cents: int = 0,
    refunded_cents: int = 0,
    carried_cents: int = 0,
    terms: Pricing | None = None,
) -> dict[str, Any]:
    return {
        "id": invoice.id,
        "number": invoice.number,
        "funder_id": invoice.funder_id,
        "period_start": invoice.period_start.isoformat(),
        "period_end": invoice.period_end.isoformat(),
        "state": str(invoice.state),
        "voided_on": invoice.voided_on.isoformat() if invoice.voided_on else None,
        "void_notice": invoice.void_notice,
        "issued_on": invoice.issued_on.isoformat() if invoice.issued_on else None,
        "due_on": invoice.due_on.isoformat() if invoice.due_on else None,
        "minutes_billed": invoice.minutes_billed,
        "subtotal_cents": invoice.subtotal_cents,
        "tax_cents": invoice.tax_cents,
        "total_cents": invoice.total_cents,
        "credited_cents": invoice.credited_cents,
        "retained_cents": invoice.retained_cents,
        "disputed_cents": disputed_cents,
        "written_off_cents": written_off_cents,
        "refunded_cents": refunded_cents,
        "carried_cents": carried_cents,
        "pricing": terms.payload() if terms is not None else None,
        "pricing_notice": terms.notice if terms else "original pricing terms not recorded",
        "net_paid_cents": sum(p.amount_cents for p in payments) - refunded_cents,
        "due_cents": due_cents,
        "net_tax_cents": tax_after_credits(
            basis_cents=invoice.subtotal_cents + invoice.tax_cents,
            tax_cents=invoice.tax_cents,
            credited_cents=invoice.credited_cents,
        ),
        "lines": [
            {
                "client": line.client_reference,
                "description": line.description,
                "visits": line.visits,
                "minutes": line.minutes,
                "rate_cents": line.rate_cents,
                "amount_cents": line.amount_cents,
                "funded": line.funded,
            }
            for line in lines
        ],
        "payments": [
            {
                "amount_cents": payment.amount_cents,
                "received_on": payment.received_on.isoformat(),
                "method": str(payment.method),
            }
            for payment in payments
        ],
    }


def invoice_text(
    invoice: Invoice,
    lines: Sequence[InvoiceLine],
    payments: Sequence[Payment],
    agency_name: str = "",
    *,
    disputed_cents: int = 0,
    due_cents: int = 0,
    written_off_cents: int = 0,
    refunded_cents: int = 0,
    carried_cents: int = 0,
    terms: Pricing | None = None,
) -> str:
    out = [f"{agency_name}  {invoice.number}  [{invoice.state}]"] if agency_name else []
    out.append(
        f"{invoice.number}  [{invoice.state}]  "
        f"{invoice.period_start.isoformat()} to {invoice.period_end.isoformat()}"
    )
    if terms is None:
        out.append("  original pricing terms not recorded")
    else:
        if terms.notice:
            out.append(f"  {terms.notice}")
        if terms.replaces_number:
            out.append(f"  replaces {terms.replaces_number}")
        if terms.tax_reason:
            out.append(f"  manual tax {terms.tax[0][1]} bp, reason: {terms.tax_reason}")
    if invoice.void_notice:
        out.append(f"  {invoice.void_notice}")
    if invoice.issued_on and invoice.due_on:
        out.append(f"  issued {invoice.issued_on.isoformat()}, due {invoice.due_on.isoformat()}")
    for line in lines:
        rate = f"at {money(line.rate_cents)} per hour  " if terms and terms.by_rate else ""
        marker = "" if line.funded else "  (unfunded)"
        out.append(
            f"  {line.client_reference}  {line.minutes:>5} min  {rate}"
            f"{money(line.amount_cents):>12}  {line.description}{marker}"
        )
    out.append(f"  {'subtotal':>28} {money(invoice.subtotal_cents):>12}")
    out.append(f"  {'tax':>28} {money(invoice.tax_cents):>12}")
    if invoice.retained_cents:
        # The funder holds this back under the contract, so it has to appear between the tax
        # and the total: without it the printed lines add up to more than the total, and the
        # difference is the one number on the invoice nobody can explain.
        out.append(f"  {'retained':>28} {money(-invoice.retained_cents):>12}")
    out.append(f"  {'total':>28} {money(invoice.total_cents):>12}")
    if invoice.credited_cents:
        out.append(f"  {'credited':>28} {money(-invoice.credited_cents):>12}")
    paid = sum(payment.amount_cents for payment in payments)
    if paid:
        out.append(f"  {'paid':>28} {money(paid):>12}")
    if refunded_cents:
        out.append(f"  {'refunded':>28} {money(-refunded_cents):>12}")
        out.append(f"  {'net paid':>28} {money(paid - refunded_cents):>12}")
    if carried_cents:
        out.append(f"  {'from previous invoice':>28} {money(-carried_cents):>12}")
    if written_off_cents:
        out.append(f"  {'written off':>28} {money(-written_off_cents):>12}")
    if due_cents:
        # What the funder still owes, the same figure `invoice list` prints, so the two commands
        # cannot say different things about the same invoice.
        out.append(f"  {'balance':>28} {money(due_cents):>12}")
    if disputed_cents:
        out.append(f"  {'disputed (not due)':>28} {money(disputed_cents):>12}")
    return "\n".join(out)


def credit_payload(note: CreditNote) -> dict[str, Any]:
    return {
        "id": note.id,
        "invoice_id": note.invoice_id,
        "amount_cents": note.amount_cents,
        "reason": note.reason,
        "issued_on": note.issued_on.isoformat(),
        "created_by": note.created_by,
    }


def credits_text(notes: Sequence[CreditNote]) -> str:
    return listing(
        notes,
        "No credit notes on that invoice.",
        ["Issued", "Amount", "Reason", "By"],
        lambda note: [
            note.issued_on.isoformat(),
            money(note.amount_cents),
            note.reason,
            note.created_by,
        ],
    )


def dispute_payload(dispute: InvoiceDispute) -> dict[str, Any]:
    return {
        "id": dispute.id,
        "invoice_id": dispute.invoice_id,
        "amount_cents": dispute.amount_cents,
        "reason": dispute.reason,
        "opened_on": dispute.opened_on.isoformat(),
        "resolved_on": dispute.resolved_on.isoformat() if dispute.resolved_on else None,
        "outcome": dispute.outcome,
        "note": dispute.note,
        "created_by": dispute.created_by,
    }


def disputes_text(disputes: Sequence[InvoiceDispute]) -> str:
    return listing(
        disputes,
        "No disputes on that invoice.",
        ["Opened", "Amount", "Reason", "Settled", "Outcome"],
        lambda dispute: [
            dispute.opened_on.isoformat(),
            money(dispute.amount_cents),
            dispute.reason,
            dispute.resolved_on.isoformat() if dispute.resolved_on else "-",
            dispute.outcome or "open",
        ],
    )


def allocations_text(allocations: Sequence[Allocation], total_cents: int) -> str:
    """What one lump sum did, invoice by invoice, in the order it was applied."""
    body = table(
        ["Invoice", "Due", "Paid"],
        [
            [allocation.number, allocation.due_on.isoformat(), money(allocation.amount_cents)]
            for allocation in allocations
        ],
    )
    return f"{money(total_cents)} across {len(allocations)} invoice(s)\n{body}"


def open_disputes_text(rows: Sequence[OpenDispute]) -> str:
    return listing(
        rows,
        "No disputes are waiting on a funder.",
        ["Invoice", "Funder", "Opened", "Days", "Amount", "Reason"],
        lambda row: [
            row.invoice_number,
            row.funder_reference,
            row.opened_on.isoformat(),
            str(row.days_open),
            money(row.amount_cents),
            row.reason,
        ],
    )


def statement_payload(account: Statement) -> dict[str, Any]:
    return {
        "funder": account.funder_reference,
        "name": account.funder_name,
        "period_start": account.period_start.isoformat(),
        "period_end": account.period_end.isoformat(),
        "opening_cents": account.opening_cents,
        "invoiced_cents": account.invoiced_cents,
        "credited_cents": account.credited_cents,
        "voided_cents": account.voided_cents,
        "written_off_cents": account.written_off_cents,
        "notices": list(account.notices),
        "paid_cents": account.paid_cents,
        "refunded_cents": account.refunded_cents,
        "in_query_cents": account.in_query_cents,
        "closing_cents": account.closing_cents,
        "lines": [
            {
                "on": line.on.isoformat(),
                "kind": line.kind,
                "reference": line.reference,
                "detail": line.detail,
                "amount_cents": line.amount_cents,
                "balance_cents": line.balance_cents,
            }
            for line in account.lines
        ],
    }


def statement_text(account: Statement) -> str:
    header = (
        f"{account.funder_name} ({account.funder_reference}) "
        f"{account.period_start.isoformat()}..{account.period_end.isoformat()}\n"
        f"opening {money(account.opening_cents)}  "
        f"invoiced {money(account.invoiced_cents)}  "
        f"voided {money(account.voided_cents)}  "
        f"credited {money(account.credited_cents)}  "
        f"written off {money(account.written_off_cents)}  "
        f"paid {money(account.paid_cents)}  "
        f"refunded {money(account.refunded_cents)}  "
        f"in query {money(account.in_query_cents)}  "
        f"closing {money(account.closing_cents)}"
    )
    body = table(
        ["Date", "Kind", "Invoice", "Detail", "Amount", "Balance"],
        [
            [
                line.on.isoformat(),
                line.kind,
                line.reference,
                line.detail,
                money(line.amount_cents),
                money(line.balance_cents),
            ]
            for line in account.lines
        ]
        or [["-", "no movements in that period", "", "", "", money(account.closing_cents)]],
    )
    return "\n".join((header, *account.notices, body))


def reminders_text(rows: Sequence[InvoiceReminder]) -> str:
    return listing(
        rows,
        "No reminders have been sent about that invoice.",
        ["Sent", "Channel", "Note", "By"],
        lambda row: [row.sent_on.isoformat(), str(row.channel), row.note, row.created_by],
    )


def decimal_cents(cents: int) -> str:
    """Cents as a decimal string, without a float ever being created."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}{whole}.{part:02d}"


def statement_csv(account: Statement) -> str:
    """The statement as CSV, because a finance team reconciles in a spreadsheet.

    The opening balance is a row of its own rather than a header, so every line of
    the file has the same shape and a reader can sum the amount column without
    knowing which row it started from.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["date", "kind", "reference", "detail", "amount", "balance"])
    writer.writerow(
        [
            account.period_start.isoformat(),
            "opening",
            "",
            f"balance brought forward for {account.funder_reference}",
            "",
            decimal_cents(account.opening_cents),
        ]
    )
    for notice in account.notices:
        writer.writerow(["", "notice", "", notice, "", ""])
    for line in account.lines:
        writer.writerow(
            [
                line.on.isoformat(),
                line.kind,
                line.reference,
                line.detail,
                decimal_cents(line.amount_cents),
                decimal_cents(line.balance_cents),
            ]
        )
    writer.writerow(
        [
            account.period_end.isoformat(),
            "closing",
            "",
            "in query" if account.in_query_cents else "",
            "",
            decimal_cents(account.closing_cents),
        ]
    )
    return buffer.getvalue().rstrip("\n")
