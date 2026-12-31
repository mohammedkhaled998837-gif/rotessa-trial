"""The money views read on another axis, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.debt_movement import FunderBalance
from rotessa.domain.money_figures import (
    BadDebt,
    CashGap,
    CollectionRate,
    FunderExposure,
    MarginMonth,
)
from rotessa.domain.money_groups import MonthTotal
from rotessa.domain.money_views import CashMonth


def cash_month_text(rows: Sequence[CashMonth], totals: dict[str, int]) -> str:
    """The monthly cash view with the window's totals underneath."""
    body = listing(
        rows,
        "No money moved in that period.",
        ["Month", "Invoiced", "Received", "Refunded", "Net"],
        lambda row: [
            row.month_start.isoformat()[:7],
            money(row.invoiced_cents),
            money(row.received_cents),
            money(row.refunded_cents),
            money(row.net_cents),
        ],
    )
    return (
        f"{body}\n"
        f"  invoiced {money(totals['invoiced_cents'])}  "
        f"received {money(totals['received_cents'])}  "
        f"refunded {money(totals['refunded_cents'])}  "
        f"net {money(totals['net_cents'])}"
    )


def cash_month_csv(rows: Sequence[CashMonth]) -> str:
    """The same rows as a file, one month per line."""
    return csv_text(
        ["month", "invoiced", "received", "refunded", "net"],
        [
            [
                row.month_start.isoformat()[:7],
                decimal_cents(row.invoiced_cents),
                decimal_cents(row.received_cents),
                decimal_cents(row.refunded_cents),
                decimal_cents(row.net_cents),
            ]
            for row in rows
        ],
    )


def month_totals_text(rows: Sequence[MonthTotal], what: str) -> str:
    """One month per line with what it came to, oldest first."""
    body = listing(
        rows,
        f"Nothing {what} in that period.",
        ["Month", "Lines", "Amount"],
        lambda row: [row.month_start.isoformat()[:7], str(row.lines), money(row.amount_cents)],
    )
    return f"{body}\n  {what}: {money(sum(row.amount_cents for row in rows))}"


def month_totals_csv(rows: Sequence[MonthTotal]) -> str:
    """The same rows as a file, one month per line."""
    return csv_text(
        ["month", "lines", "amount"],
        [
            [row.month_start.isoformat()[:7], str(row.lines), decimal_cents(row.amount_cents)]
            for row in rows
        ],
    )


def funder_balances_text(rows: Sequence[FunderBalance], total_cents: int) -> str:
    """What each funder owes, with the total the ledger closes on."""
    body = listing(
        rows,
        "Nothing is owed.",
        ["Funder", "Balance"],
        lambda row: [row.funder_reference, money(row.balance_cents)],
    )
    return f"{body}\n  balance {money(total_cents)}"


def funder_balances_csv(rows: Sequence[FunderBalance]) -> str:
    """The same rows as a file, one funder per line."""
    return csv_text(
        ["funder", "balance"],
        [[row.funder_reference, decimal_cents(row.balance_cents)] for row in rows],
    )


def month_minutes_text(rows: Sequence[MonthTotal]) -> str:
    """The months of a report measured in minutes rather than money."""
    body = listing(
        rows,
        "No minutes went beyond a cap in that period.",
        ["Month", "Invoices", "Minutes"],
        lambda row: [row.month_start.isoformat()[:7], str(row.lines), str(row.amount_cents)],
    )
    return f"{body}\n  unfunded {sum(row.amount_cents for row in rows)} minutes"


def month_minutes_csv(rows: Sequence[MonthTotal]) -> str:
    """The same rows as a file, minutes rather than money."""
    return csv_text(
        ["month", "lines", "minutes"],
        [[row.month_start.isoformat()[:7], str(row.lines), str(row.amount_cents)] for row in rows],
    )


def collection_rate_text(rows: Sequence[CollectionRate]) -> str:
    """How much of each funder's billing has been collected, as a percentage."""
    return listing(
        rows,
        "Nothing was invoiced in that period.",
        ["Funder", "Invoices", "Invoiced", "Collected", "Rate"],
        lambda row: [
            row.funder_reference,
            str(row.invoices),
            money(row.invoiced_cents),
            money(row.collected_cents),
            f"{row.rate_bp / 100:.1f}%",
        ],
    )


def collection_rate_csv(rows: Sequence[CollectionRate]) -> str:
    """The same rows as a file, with the rate in percent to two places."""
    return csv_text(
        ["funder", "invoices", "invoiced", "collected", "rate_percent"],
        [
            [
                row.funder_reference,
                str(row.invoices),
                decimal_cents(row.invoiced_cents),
                decimal_cents(row.collected_cents),
                f"{row.rate_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )


def cash_gap_text(rows: Sequence[CashGap], total_gap_cents: int) -> str:
    """Billing against collection, month by month, with the gap underneath."""
    body = listing(
        rows,
        "No money moved in that period.",
        ["Month", "Invoiced", "Collected", "Gap"],
        lambda row: [
            row.month_start.isoformat()[:7],
            money(row.invoiced_cents),
            money(row.received_cents),
            money(row.gap_cents),
        ],
    )
    return f"{body}\n  gap {money(total_gap_cents)}"


def cash_gap_csv(rows: Sequence[CashGap]) -> str:
    """The same rows as a file, one month per line."""
    return csv_text(
        ["month", "invoiced", "collected", "gap"],
        [
            [
                row.month_start.isoformat()[:7],
                decimal_cents(row.invoiced_cents),
                decimal_cents(row.received_cents),
                decimal_cents(row.gap_cents),
            ]
            for row in rows
        ],
    )


def margin_text(rows: Sequence[MarginMonth], margin_cents: int) -> str:
    """Billing, cost and what was left, month by month."""
    body = listing(
        rows,
        "Nothing was billed in that period.",
        ["Month", "Billed", "Cost", "Margin", "Rate"],
        lambda row: [
            row.month_start.isoformat()[:7],
            money(row.revenue_cents),
            money(row.cost_cents),
            money(row.margin_cents),
            f"{row.margin_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  margin {money(margin_cents)}"


def margin_csv(rows: Sequence[MarginMonth]) -> str:
    """The same rows as a file, with the margin in percent to two places."""
    return csv_text(
        ["month", "billed", "cost", "margin", "margin_percent"],
        [
            [
                row.month_start.isoformat()[:7],
                decimal_cents(row.revenue_cents),
                decimal_cents(row.cost_cents),
                decimal_cents(row.margin_cents),
                f"{row.margin_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )


def bad_debt_text(exposure: BadDebt) -> str:
    """The three kinds of trouble, and the share of billing they come to."""
    lines = [
        ["Billed with tax in the period", money(exposure.billed_cents)],
        ["Written off", money(exposure.written_off_cents)],
        ["Held in disputes", money(exposure.disputed_cents)],
        ["Over ninety days late", money(exposure.overdue_cents)],
        ["Exposure", money(exposure.exposure_cents)],
        ["Share of billing", f"{exposure.share_bp / 100:.1f}%"],
    ]
    return listing(lines, "Nothing to report.", ["Line", "Amount"], lambda row: list(row))


def bad_debt_csv(exposure: BadDebt) -> str:
    """The same lines as a file, one per line."""
    return csv_text(
        ["line", "amount"],
        [
            ["billed", decimal_cents(exposure.billed_cents)],
            ["written_off", decimal_cents(exposure.written_off_cents)],
            ["disputed", decimal_cents(exposure.disputed_cents)],
            ["overdue", decimal_cents(exposure.overdue_cents)],
            ["exposure", decimal_cents(exposure.exposure_cents)],
            ["share_percent", f"{exposure.share_bp / 100:.2f}"],
        ],
    )


def exposure_by_funder_text(rows: Sequence[FunderExposure], exposure_cents: int) -> str:
    """One funder per line with the three kinds of trouble beside it."""
    body = listing(
        rows,
        "Nothing is exposed.",
        ["Funder", "Written off", "Disputed", "Overdue", "Exposure"],
        lambda row: [
            row.funder_reference,
            money(row.written_off_cents),
            money(row.disputed_cents),
            money(row.overdue_cents),
            money(row.exposure_cents),
        ],
    )
    return f"{body}\n  exposure {money(exposure_cents)}"


def exposure_by_funder_csv(rows: Sequence[FunderExposure]) -> str:
    """The same rows as a file, one funder per line."""
    return csv_text(
        ["funder", "written_off", "disputed", "overdue", "exposure"],
        [
            [
                row.funder_reference,
                decimal_cents(row.written_off_cents),
                decimal_cents(row.disputed_cents),
                decimal_cents(row.overdue_cents),
                decimal_cents(row.exposure_cents),
            ]
            for row in rows
        ],
    )
