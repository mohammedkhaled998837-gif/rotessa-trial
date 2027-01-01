"""How often each carer's visits happen, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, percent
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_reliability import CarerReliabilityReport


def carer_reliability_table(report: CarerReliabilityReport) -> ReportTable:
    """Each carer's visits, the misses among them and what they were worth."""
    return ReportTable(
        fields=[
            "carer_reference",
            "carer_name",
            "rostered",
            "completed",
            "missed",
            "missed_bp",
            "missed_minutes",
            "missed_value_cents",
        ],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.rostered,
                row.completed,
                row.missed,
                row.missed_bp,
                row.missed_minutes,
                row.missed_value_cents,
            )
            for row in report.rows
        ],
        headings=["Carer", "Rostered", "Done", "Missed", "Rate", "Worth"],
        empty="No carer was rostered in the window.",
        total=(
            f"{report.missed} of {report.rostered} visits missed, "
            f"{money(report.missed_value_cents)} of care the clients did not get"
        ),
        display_rows=[
            [
                f"{row.carer_name} ({row.carer_reference})",
                str(row.rostered),
                str(row.completed),
                str(row.missed),
                percent(row.missed_bp),
                money(row.missed_value_cents),
            ]
            for row in report.rows
        ],
    )
