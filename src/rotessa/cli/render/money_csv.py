"""The money reports as files, one column list per report.

A credit controller hands these to a spreadsheet rather than reading them on a
terminal, so the shapes live here instead of in the command handlers: the header
and the row it describes are written together, and a column added to one is
added to the other in the same place.
"""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.cash import CashWeek, ExpectedWeek
from rotessa.domain.collection_reports import (
    ChaseDue,
    DaysToPay,
    InterestDue,
    WriteOffLine,
)
from rotessa.domain.instalments import DueInstalment
from rotessa.domain.money_reports import (
    DisputeBand,
    FunderDebt,
    OpenDispute,
    UnfundedByFunder,
)
from rotessa.domain.provision import ProvisionBucket, RetentionBand
from rotessa.domain.refunds import RefundLine


def cash_csv(rows: Sequence[CashWeek]) -> str:
    """The weekly cash view, one week per row, including the empty weeks."""
    return csv_text(
        ["week_of", "invoiced", "received", "refunded", "net"],
        [
            [
                row.week_start.isoformat(),
                decimal_cents(row.invoiced_cents),
                decimal_cents(row.received_cents),
                decimal_cents(row.refunded_cents),
                decimal_cents(row.net_cents),
            ]
            for row in rows
        ],
    )


def provision_csv(rows: Sequence[ProvisionBucket]) -> str:
    """The expected loss, band by band, with the rate that produced it."""
    return csv_text(
        ["band", "owed", "rate_bp", "provision"],
        [
            [
                row.label,
                decimal_cents(row.due_cents),
                str(row.rate_bp),
                decimal_cents(row.provision_cents),
            ]
            for row in rows
        ],
    )


def chases_csv(rows: Sequence[ChaseDue]) -> str:
    """The late invoices nobody has chased, with the silence in days."""
    return csv_text(
        ["invoice", "funder", "due_on", "owed", "last_chased", "days_since_chase"],
        [
            [
                row.invoice_number,
                row.funder_reference,
                row.due_on.isoformat(),
                decimal_cents(row.due_cents),
                row.last_chased_on.isoformat() if row.last_chased_on else "",
                "" if row.days_since_chase is None else str(row.days_since_chase),
            ]
            for row in rows
        ],
    )


def dso_csv(rows: Sequence[DaysToPay]) -> str:
    """How long each funder took to pay, averaged and at its worst."""
    return csv_text(
        ["funder", "invoices", "average_days", "slowest_days"],
        [
            [
                row.funder_reference,
                str(row.invoices),
                str(row.average_days),
                str(row.slowest_days),
            ]
            for row in rows
        ],
    )


def write_offs_csv(rows: Sequence[WriteOffLine]) -> str:
    """The balances given up on, with who gave up on them and why."""
    return csv_text(
        ["written_off_on", "invoice", "funder", "amount", "reason", "by"],
        [
            [
                row.written_off_on.isoformat(),
                row.invoice_number,
                row.funder_reference,
                decimal_cents(row.amount_cents),
                row.reason,
                row.created_by,
            ]
            for row in rows
        ],
    )


def refunds_csv(rows: Sequence[RefundLine]) -> str:
    """The money sent back in the period, one refund per row."""
    return csv_text(
        ["refunded_on", "invoice", "funder", "amount", "reason", "by"],
        [
            [
                row.refunded_on.isoformat(),
                row.invoice_number,
                row.funder_reference,
                decimal_cents(row.amount_cents),
                row.reason,
                row.created_by,
            ]
            for row in rows
        ],
    )


def instalments_csv(rows: Sequence[DueInstalment]) -> str:
    """The instalments that have come due, with how late each one is."""
    return csv_text(
        ["invoice", "funder", "part", "due_on", "amount", "days_overdue"],
        [
            [
                row.invoice_number,
                row.funder_reference,
                str(row.sequence),
                row.due_on.isoformat(),
                decimal_cents(row.amount_cents),
                str(row.days_overdue),
            ]
            for row in rows
        ],
    )


def interest_csv(rows: Sequence[InterestDue]) -> str:
    """The interest that has accrued on each late invoice, at the rate asked for."""
    return csv_text(
        ["invoice", "funder", "due_on", "days_late", "owed", "interest"],
        [
            [
                row.invoice_number,
                row.funder_reference,
                row.due_on.isoformat(),
                str(row.days_late),
                decimal_cents(row.due_cents),
                decimal_cents(row.interest_cents),
            ]
            for row in rows
        ],
    )


def disputes_csv(rows: Sequence[OpenDispute]) -> str:
    """The arguments still open with a funder, with how long each has been open."""
    return csv_text(
        ["invoice", "funder", "amount", "opened_on", "days_open", "reason"],
        [
            [
                row.invoice_number,
                row.funder_reference,
                decimal_cents(row.amount_cents),
                row.opened_on.isoformat(),
                str(row.days_open),
                row.reason,
            ]
            for row in rows
        ],
    )


def unfunded_csv(rows: Sequence[UnfundedByFunder]) -> str:
    """The care given beyond each funder's cap, which is money nobody is asked for."""
    return csv_text(
        ["funder", "minutes", "invoices"],
        [[row.funder_reference, str(row.minutes), str(row.invoices)] for row in rows],
    )


def expected_cash_csv(rows: Sequence[ExpectedWeek]) -> str:
    """The weeks ahead as a file, so a forecast can go into a cash-flow sheet."""
    return csv_text(
        ["week_of", "invoices", "expected"],
        [
            [row.week_start.isoformat(), str(row.invoices), decimal_cents(row.expected_cents)]
            for row in rows
        ],
    )


def dispute_ageing_csv(rows: Sequence[DisputeBand]) -> str:
    """The dispute bands as a file, so a credit controller can chart the backlog."""
    return csv_text(
        ["band", "disputes", "held"],
        [[row.label, str(row.disputes), decimal_cents(row.held_cents)] for row in rows],
    )


def retention_ageing_csv(rows: Sequence[RetentionBand]) -> str:
    """The retention bands as a file, so the oldest money is the first thing read."""
    return csv_text(
        ["held_for", "invoices", "retained"],
        [[row.label, str(row.invoices), decimal_cents(row.retained_cents)] for row in rows],
    )


def ageing_by_funder_csv(rows: Sequence[FunderDebt]) -> str:
    """Who owes what as a file, one funder per line."""
    return csv_text(
        ["funder", "invoices", "due", "overdue", "oldest_days"],
        [
            [
                row.funder_reference,
                str(row.invoices),
                decimal_cents(row.due_cents),
                decimal_cents(row.overdue_cents),
                str(row.oldest_days),
            ]
            for row in rows
        ],
    )
