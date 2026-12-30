"""How often each carer's visits happen, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_reliability import CarerReliabilityReport


def carer_reliability_text(report: CarerReliabilityReport) -> str:
    """Each carer's visits, the misses among them and what they were worth."""
    body = listing(
        report.rows,
        "No carer was rostered in the window.",
        ["Carer", "Rostered", "Done", "Missed", "Rate", "Worth"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            str(row.rostered),
            str(row.completed),
            str(row.missed),
            percent(row.missed_bp),
            money(row.missed_value_cents),
        ],
    )
    return (
        f"{body}\n  {report.missed} of {report.rostered} visits missed, "
        f"{money(report.missed_value_cents)} of care the clients did not get"
    )


def carer_reliability_csv(report: CarerReliabilityReport) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "rostered",
            "completed",
            "missed",
            "missed_bp",
            "missed_minutes",
            "missed_value_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.rostered),
                str(row.completed),
                str(row.missed),
                str(row.missed_bp),
                str(row.missed_minutes),
                str(row.missed_value_cents),
            ]
            for row in report.rows
        ],
    )
