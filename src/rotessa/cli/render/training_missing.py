"""Carers missing a course, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_missing import TrainingMissing


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def training_missing_text(report: TrainingMissing) -> str:
    """Every active carer with no record of the course."""
    body = listing(
        report.rows,
        f"Every active carer has done the {report.course} course.",
        ["Carer"],
        lambda row: [row.carer_reference],
    )
    return (
        f"{body}\n  {report.carers} of {report.carers_on_books} active carers have no "
        f"{report.course} course on record ({_share(report.share)} of the books)"
    )


def training_missing_csv(report: TrainingMissing) -> str:
    """The same rows as a file."""
    return csv_text(["carer_reference"], [[row.carer_reference] for row in report.rows])
