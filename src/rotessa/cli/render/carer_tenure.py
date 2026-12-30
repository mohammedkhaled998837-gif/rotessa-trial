"""How long each carer has been on the books, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_tenure import CarerTenure


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def carer_tenure_text(report: CarerTenure) -> str:
    """Each carer's stay, the care they delivered and what it cost."""
    body = listing(
        report.rows,
        "No carers on the books.",
        ["Carer", "Status", "Joined", "Months", "Hours", "Pay"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            row.status,
            row.joined_on.isoformat(),
            str(row.months),
            _hours(row.delivered_minutes),
            money(row.pay_cents),
        ],
    )
    return (
        f"{body}\n  {len(report.active)} carers on the books, a median of "
        f"{report.median_months} months; {len(report.leavers)} have left, a median stay of "
        f"{report.leaver_median_months} months"
    )


def carer_tenure_csv(report: CarerTenure) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "status",
            "joined_on",
            "months",
            "delivered_minutes",
            "pay_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.status,
                row.joined_on.isoformat(),
                str(row.months),
                str(row.delivered_minutes),
                str(row.pay_cents),
            ]
            for row in report.rows
        ],
    )
