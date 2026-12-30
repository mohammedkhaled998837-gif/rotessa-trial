"""The reports that decide who to chase, formatted for the terminal."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing, money, percent
from rotessa.domain.collection_reports import ChaseDue, DaysToPay, InterestDue, WriteOffLine
from rotessa.domain.instalments import DueInstalment
from rotessa.domain.money_reports import DisputeBand, FunderDebt
from rotessa.domain.provision import ProvisionBucket
from rotessa.domain.refunds import RefundLine
from rotessa.store.records import Instalment, Refund, WriteOff


def write_off_payload(write_off: WriteOff) -> dict[str, Any]:
    return {
        "id": write_off.id,
        "invoice_id": write_off.invoice_id,
        "amount_cents": write_off.amount_cents,
        "reason": write_off.reason,
        "written_off_on": write_off.written_off_on.isoformat(),
        "created_by": write_off.created_by,
    }


def write_offs_text(write_offs: Sequence[WriteOff]) -> str:
    return listing(
        write_offs,
        "Nothing has been written off on that invoice.",
        ["Written off", "Amount", "Reason", "By"],
        lambda write_off: [
            write_off.written_off_on.isoformat(),
            money(write_off.amount_cents),
            write_off.reason,
            write_off.created_by,
        ],
    )


def write_offs_report_text(rows: Sequence[WriteOffLine]) -> str:
    return listing(
        rows,
        "No balances were written off in that period.",
        ["Written off", "Invoice", "Funder", "Amount", "Reason", "By"],
        lambda row: [
            row.written_off_on.isoformat(),
            row.invoice_number,
            row.funder_reference,
            money(row.amount_cents),
            row.reason,
            row.created_by,
        ],
    )


def chases_text(rows: Sequence[ChaseDue]) -> str:
    return listing(
        rows,
        "Nothing is late and unchased.",
        ["Invoice", "Funder", "Due", "Owed", "Last chased"],
        lambda row: [
            row.invoice_number,
            row.funder_reference,
            row.due_on.isoformat(),
            money(row.due_cents),
            row.last_chased_on.isoformat() if row.last_chased_on else "never",
        ],
    )


def dso_text(rows: Sequence[DaysToPay]) -> str:
    return listing(
        rows,
        "No settled invoices in that period.",
        ["Funder", "Invoices", "Average days", "Slowest"],
        lambda row: [
            row.funder_reference,
            str(row.invoices),
            str(row.average_days),
            str(row.slowest_days),
        ],
    )


def interest_text(rows: Sequence[InterestDue]) -> str:
    return listing(
        rows,
        "Nothing is late, so no interest has accrued.",
        ["Invoice", "Funder", "Due", "Days late", "Owed", "Interest"],
        lambda row: [
            row.invoice_number,
            row.funder_reference,
            row.due_on.isoformat(),
            str(row.days_late),
            money(row.due_cents),
            money(row.interest_cents),
        ],
    )


def instalments_text(rows: Sequence[Instalment]) -> str:
    return listing(
        rows,
        "No schedule has been agreed on that invoice.",
        ["Part", "Due", "Amount"],
        lambda row: [str(row.sequence), row.due_on.isoformat(), money(row.amount_cents)],
    )


def instalments_due_text(rows: Sequence[DueInstalment]) -> str:
    return listing(
        rows,
        "No instalments are due.",
        ["Invoice", "Funder", "Part", "Due", "Amount", "Days late"],
        lambda row: [
            row.invoice_number,
            row.funder_reference,
            str(row.sequence),
            row.due_on.isoformat(),
            money(row.amount_cents),
            str(row.days_overdue),
        ],
    )


def instalment_payload(row: Instalment) -> dict[str, Any]:
    return {
        "invoice_id": row.invoice_id,
        "sequence": row.sequence,
        "amount_cents": row.amount_cents,
        "due_on": row.due_on.isoformat(),
        "created_by": row.created_by,
    }


def refund_payload(row: Refund) -> dict[str, Any]:
    return {
        "id": row.id,
        "invoice_id": row.invoice_id,
        "amount_cents": row.amount_cents,
        "reason": row.reason,
        "refunded_on": row.refunded_on.isoformat(),
        "created_by": row.created_by,
    }


def refunds_text(rows: Sequence[Refund]) -> str:
    return listing(
        rows,
        "Nothing has been refunded on that invoice.",
        ["Refunded", "Amount", "Reason", "By"],
        lambda row: [
            row.refunded_on.isoformat(),
            money(row.amount_cents),
            row.reason,
            row.created_by,
        ],
    )


def refunds_report_text(rows: Sequence[RefundLine]) -> str:
    return listing(
        rows,
        "No money was sent back in that period.",
        ["Refunded", "Invoice", "Funder", "Amount", "Reason", "By"],
        lambda row: [
            row.refunded_on.isoformat(),
            row.invoice_number,
            row.funder_reference,
            money(row.amount_cents),
            row.reason,
            row.created_by,
        ],
    )


def provision_text(rows: Sequence[ProvisionBucket], total_cents: int) -> str:
    table = listing(
        rows,
        "Nothing is late, so nothing has been provided for.",
        ["Band", "Owed", "Rate", "Provision"],
        lambda row: [
            row.label,
            money(row.due_cents),
            percent(row.rate_bp),
            money(row.provision_cents),
        ],
    )
    return f"{table}\n  {'':>12}  total provision  {money(total_cents)}"


def csv_text(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """A report as CSV, so it can be handed to somebody who works in a spreadsheet."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().rstrip("\n")


def dispute_ageing_text(rows: Sequence[DisputeBand], held_cents: int) -> str:
    """The arguments by age band, with the money they are holding at the end."""
    body = listing(
        rows,
        "No dispute is open.",
        ["Band", "Disputes", "Held"],
        lambda row: [row.label, str(row.disputes), money(row.held_cents)],
    )
    return f"{body}\n  held {money(held_cents)}"


def ageing_by_funder_text(rows: Sequence[FunderDebt], overdue_cents: int) -> str:
    """Who owes what, with the late part beside the total."""
    body = listing(
        rows,
        "Nothing is owed.",
        ["Funder", "Invoices", "Due", "Overdue", "Oldest"],
        lambda row: [
            row.funder_reference,
            str(row.invoices),
            money(row.due_cents),
            money(row.overdue_cents),
            f"{row.oldest_days}d",
        ],
    )
    return f"{body}\n  overdue {money(overdue_cents)}"
