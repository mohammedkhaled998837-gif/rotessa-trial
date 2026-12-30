"""How often medicine was refused, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refusal_trend import RefusalTrend


def refusal_trend_text(report: RefusalTrend) -> str:
    """Each month's doses and the ones refused."""
    body = listing(
        report.rows,
        "No dose was recorded in the window.",
        ["Month", "Doses", "Refused", "Withheld", "Share"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.doses),
            str(row.refused),
            str(row.withheld),
            percent(row.refused_bp),
        ],
    )
    return (
        f"{body}\n  {report.refused} refusals out of {report.doses} doses, "
        f"{percent(report.refused_bp)} across the window"
    )


def refusal_trend_csv(report: RefusalTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "doses", "refused", "withheld", "refused_bp"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.doses),
                str(row.refused),
                str(row.withheld),
                str(row.refused_bp),
            ]
            for row in report.rows
        ],
    )
