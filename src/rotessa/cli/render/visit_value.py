"""What a visit is worth against its cost, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.cli.render.unpaid_care import unpaid_care_line
from rotessa.domain.visit_value import VisitValueReport


def visit_value_text(report: VisitValueReport) -> str:
    """Each length band's visits, value, pay and margin an hour."""
    body = listing(
        report.bands,
        "No completed visit in the window.",
        ["Length", "Visits", "Value", "Pay", "Margin", "An hour"],
        lambda band: [
            band.band,
            str(band.visits),
            money(band.billed_cents),
            money(band.pay_cents),
            money(band.margin_cents),
            money(band.margin_per_hour_cents),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits, {money(report.margin_cents)} of margin"
        f"\n{unpaid_care_line(report.unfunded_minutes, 'The booked time of every visit')}"
    )


def visit_value_csv(report: VisitValueReport) -> str:
    """The same rows as a file, one band each."""
    return csv_text(
        ["band", "visits", "minutes", "billed_cents", "pay_cents", "margin_cents"],
        [
            [
                band.band,
                str(band.visits),
                str(band.minutes),
                str(band.billed_cents),
                str(band.pay_cents),
                str(band.margin_cents),
            ]
            for band in report.bands
        ],
    )
