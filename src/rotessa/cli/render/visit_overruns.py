"""The care that ran over and was never billed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_overruns import OverrunReport


def visit_overruns_text(report: OverrunReport) -> str:
    """Each client's overrunning visits, the extra minutes and their value."""
    body = listing(
        report.clients,
        "No visit ran materially over its booking.",
        ["Client", "Name", "Visits", "Extra minutes", "Value"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.visits),
            str(row.extra_minutes),
            money(row.value_cents),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits ran over by {report.extra_minutes} minutes, "
        f"{money(report.value_cents)} unbilled"
    )


def visit_overruns_csv(report: OverrunReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "visits", "extra_minutes", "value_cents"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.visits),
                str(row.extra_minutes),
                str(row.value_cents),
            ]
            for row in report.clients
        ],
    )
