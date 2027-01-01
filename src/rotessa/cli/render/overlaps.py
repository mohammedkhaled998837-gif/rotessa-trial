"""Visits one carer is booked on twice, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.overlaps import Overlaps


def overlaps_table(report: Overlaps) -> ReportTable:
    """Each clash, the two visits in it and what the shared minutes cost."""
    return ReportTable(
        fields=[
            "carer_reference",
            "carer_name",
            "day",
            "first_client",
            "first_window",
            "second_client",
            "second_window",
            "minutes",
            "pay_cents",
        ],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.day.isoformat(),
                row.first_client,
                row.first_window,
                row.second_client,
                row.second_window,
                row.minutes,
                row.pay_cents,
            )
            for row in report.rows
        ],
        headings=["Carer", "Day", "First", "Second", "Minutes", "Pay"],
        empty="No carer is booked on two visits at once.",
        total=(
            f"{report.minutes} minutes double-booked over {len(report.rows)} pairs "
            f"across {report.carers} carers, {money(report.pay_cents)} of pay"
        ),
        display_rows=[
            [
                f"{row.carer_name} ({row.carer_reference})",
                row.day.isoformat(),
                f"{row.first_client} {row.first_window}",
                f"{row.second_client} {row.second_window}",
                str(row.minutes),
                money(row.pay_cents),
            ]
            for row in report.rows
        ],
    )
