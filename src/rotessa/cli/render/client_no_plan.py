"""Active clients with no care plan, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_no_plan import ClientNoPlan


def client_no_plan_text(report: ClientNoPlan) -> str:
    """The client seen most recently first."""
    body = listing(
        report.rows,
        "Every active client has a plan.",
        ["Client", "Name", "Funder", "Last visit"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.funder_reference,
            "" if row.last_visit_on is None else row.last_visit_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.clients} active clients have no plan"


def client_no_plan_csv(report: ClientNoPlan) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "funder_reference", "last_visit_on"],
        [
            [
                row.client_reference,
                row.client_name,
                row.funder_reference,
                "" if row.last_visit_on is None else row.last_visit_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
