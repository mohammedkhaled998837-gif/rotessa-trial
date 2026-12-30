"""The money views that read as files: the weekly cash table and the retention.

They were part of the collection renderers until that module reached the size this
repository allows a file to reach.
"""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.cash import CashWeek, ExpectedWeek
from rotessa.domain.provision import (
    FunderProvision,
    Retained,
    RetainedInvoice,
    RetentionBand,
)


def cash_text(rows: Sequence[CashWeek], totals: dict[str, int]) -> str:
    table = listing(
        rows,
        "No money moved in that period.",
        ["Week of", "Invoiced", "Received", "Refunded", "Net"],
        lambda row: [
            row.week_start.isoformat(),
            money(row.invoiced_cents),
            money(row.received_cents),
            money(row.refunded_cents),
            money(row.net_cents),
        ],
    )
    return (
        f"{table}\n"
        f"  {'':>12}  invoiced {money(totals['invoiced_cents'])}  "
        f"received {money(totals['received_cents'])}  "
        f"refunded {money(totals['refunded_cents'])}  "
        f"net {money(totals['net_cents'])}"
    )


def retention_text(rows: Sequence[Retained], total_cents: int) -> str:
    table = listing(
        rows,
        "No retention was taken off in that period.",
        ["Funder", "Invoices", "Held back"],
        lambda row: [row.funder_reference, str(row.invoices), money(row.retained_cents)],
    )
    return f"{table}\n  {'':>12}  total held back  {money(total_cents)}"


def retention_lines_text(rows: Sequence[RetainedInvoice], total_cents: int) -> str:
    table = listing(
        rows,
        "No retention was taken off in that period.",
        ["Issued", "Invoice", "Funder", "Held back"],
        lambda row: [
            row.issued_on.isoformat(),
            row.invoice_number,
            row.funder_reference,
            money(row.retained_cents),
        ],
    )
    return f"{table}\n  {'':>12}  total held back  {money(total_cents)}"


def expected_text(rows: Sequence[ExpectedWeek], total_cents: int) -> str:
    """The weeks ahead with what each one should bring in, and the window's total."""
    table = listing(
        rows,
        "Nothing is due in that period.",
        ["Week of", "Invoices", "Expected"],
        lambda row: [row.week_start.isoformat(), str(row.invoices), money(row.expected_cents)],
    )
    return f"{table}\n  expected {money(total_cents)}"


def retention_ageing_text(rows: Sequence[RetentionBand], retained_cents: int) -> str:
    """The retention held by age, with the total still waiting to be asked for."""
    table = listing(
        rows,
        "No retention is being held.",
        ["Held for", "Invoices", "Retained"],
        lambda row: [row.label, str(row.invoices), money(row.retained_cents)],
    )
    return f"{table}\n  held {money(retained_cents)}"


def provision_by_funder_text(rows: Sequence[FunderProvision], provision_cents: int) -> str:
    """What each funder's late money is expected to lose, with the total beneath."""
    table = listing(
        rows,
        "Nothing is expected to be lost.",
        ["Funder", "Due", "Provision"],
        lambda row: [
            row.funder_reference,
            money(row.due_cents),
            money(row.provision_cents),
        ],
    )
    return f"{table}\n  provision {money(provision_cents)}"


def provision_by_funder_csv(rows: Sequence[FunderProvision]) -> str:
    """The same rows as a file, one funder per line."""
    return csv_text(
        ["funder", "due", "provision"],
        [
            [
                row.funder_reference,
                decimal_cents(row.due_cents),
                decimal_cents(row.provision_cents),
            ]
            for row in rows
        ],
    )
