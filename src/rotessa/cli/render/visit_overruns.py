"""The care that ran over and was never billed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_overruns import OverrunReport


def visit_overruns_table(report: OverrunReport) -> ReportTable:
    """Each client's overrunning visits, the extra minutes and their value."""
    return ReportTable(
        fields=["client", "name", "visits", "extra_minutes", "value_cents"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.visits,
                row.extra_minutes,
                row.value_cents,
            )
            for row in report.clients
        ],
        headings=["Client", "Name", "Visits", "Extra minutes", "Value"],
        empty="No visit ran materially over its booking.",
        total=(
            f"{report.visits} visits ran over by {report.extra_minutes} minutes, "
            f"{money(report.value_cents)} unbilled"
        ),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                str(row.visits),
                str(row.extra_minutes),
                money(row.value_cents),
            ]
            for row in report.clients
        ],
    )
