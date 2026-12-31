"""What each carer's work earns over its pay, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.cli.render.unpaid_care import unpaid_care_line
from rotessa.domain.carer_margin import CarerMargins


def carer_margin_text(report: CarerMargins) -> str:
    """Each carer's hours, what they earned and what an hour left."""
    body = listing(
        report.rows,
        "No carer delivered care in the window.",
        ["Carer", "Hours", "Earned", "Pay", "An hour"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            signed_hours(row.delivered_minutes),
            money(row.billed_cents),
            money(row.pay_cents),
            "-" if row.margin_per_hour_cents is None else money(row.margin_per_hour_cents),
        ],
    )
    return (
        f"{body}\n  {signed_hours(report.delivered_minutes)} hours delivered, "
        f"{money(report.margin_cents)} left over the pay\n"
        f"{unpaid_care_line(report.unfunded_minutes)}"
    )


def carer_margin_csv(report: CarerMargins) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "delivered_minutes",
            "billed_cents",
            "pay_cents",
            "margin_cents",
            "margin_per_hour_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.delivered_minutes),
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
                "" if row.margin_per_hour_cents is None else str(row.margin_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
