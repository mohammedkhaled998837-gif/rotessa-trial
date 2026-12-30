"""Visits after a contract ended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_after_contract import VisitAfterContractReport


def visit_after_contract_text(report: VisitAfterContractReport) -> str:
    """Latest first."""
    body = listing(
        report.rows,
        "No visit falls after the contract that funds it ended.",
        ["Client", "Funder", "Visit", "Contract ended", "Days after", "State", "Minutes"],
        lambda row: [
            row.client_reference,
            row.funder_reference,
            row.visit_date.isoformat(),
            row.ends_on.isoformat(),
            str(row.days_after),
            row.state,
            "-" if row.minutes_delivered is None else str(row.minutes_delivered),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits across {report.clients} clients fall after their "
        f"contract ended, {report.delivered_minutes} minutes of them delivered"
    )


def visit_after_contract_csv(report: VisitAfterContractReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "visit_id",
            "client_reference",
            "funder_reference",
            "visit_date",
            "ends_on",
            "days_after",
            "state",
            "minutes_delivered",
        ],
        [
            [
                row.visit_id,
                row.client_reference,
                row.funder_reference,
                row.visit_date.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_after),
                row.state,
                "" if row.minutes_delivered is None else str(row.minutes_delivered),
            ]
            for row in report.rows
        ],
    )
