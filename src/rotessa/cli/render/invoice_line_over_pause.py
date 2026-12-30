"""Invoice lines that bill a paused client."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_line_over_pause import LineOverPauseReport


def invoice_line_over_pause_text(report: LineOverPauseReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "No line bills a client whose care was paused.",
        ["Invoice", "Funder", "Client", "Minutes", "Paused from", "To", "Period"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.client_reference,
            str(row.minutes),
            row.starts_on.isoformat(),
            row.ends_on.isoformat(),
            f"{row.period_start.isoformat()} to {row.period_end.isoformat()}",
        ],
    )
    return (
        f"{body}\n  {report.lines} invoice lines worth {report.minutes} minutes across "
        f"{report.clients} clients bill a period their care was paused in"
    )


def invoice_line_over_pause_csv(report: LineOverPauseReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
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
        [
            [
                row.line_id,
                row.number,
                row.funder_reference,
                row.client_reference,
                str(row.minutes),
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.period_start.isoformat(),
                row.period_end.isoformat(),
            ]
            for row in report.rows
        ],
    )
