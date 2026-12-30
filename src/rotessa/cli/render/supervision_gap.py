"""Supervision gaps, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_gap import SupervisionGap


def _mean(value: float | None) -> str:
    """An average gap in days, or a dash when no gap closed."""
    return "-" if value is None else f"{value:.1f}"


def supervision_gap_text(report: SupervisionGap) -> str:
    """The months of the window and the gaps each closed."""
    body = listing(
        report.months,
        "No supervision was held in the window.",
        ["Month", "Held", "Carers", "Gaps closed", "Average gap", "Longest gap"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.supervisions),
            str(month.carers),
            str(month.gaps),
            _mean(month.mean_gap),
            f"{month.longest_gap}d",
        ],
    )
    return (
        f"{body}\n  the longest gap was {report.longest_gap} days, "
        f"{report.overdue} carers are past their next supervision"
    )


def supervision_gap_csv(report: SupervisionGap) -> str:
    """The same months as a file."""
    return csv_text(
        [
            "month",
            "supervisions",
            "carers",
            "gaps",
            "mean_gap_days",
            "longest_gap_days",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.supervisions),
                str(month.carers),
                str(month.gaps),
                "" if month.mean_gap is None else f"{month.mean_gap:.1f}",
                str(month.longest_gap),
            ]
            for month in report.months
        ],
    )
