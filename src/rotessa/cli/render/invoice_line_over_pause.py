"""Invoice lines that bill a paused client."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_line_over_pause import LineOverPauseReport


def invoice_line_over_pause_table(report: LineOverPauseReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "line_id",
            "number",
            "funder_reference",
            "client_reference",
            "minutes",
            "starts_on",
            "ends_on",
            "period_start",
            "period_end",
        ],
        rows=[
            (
                row.line_id,
                row.number,
                row.funder_reference,
                row.client_reference,
                row.minutes,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.period_start.isoformat(),
                row.period_end.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Client", "Minutes", "Paused from", "To", "Period"],
        empty="No funded visit falls inside a client pause.",
        total=(
            f"{report.lines} invoice lines worth {report.minutes} minutes across "
            f"{report.clients} clients include care delivered during a pause"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                row.client_reference,
                str(row.minutes),
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                f"{row.period_start.isoformat()} to {row.period_end.isoformat()}",
            ]
            for row in report.rows
        ],
    )
