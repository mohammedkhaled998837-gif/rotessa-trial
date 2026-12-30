"""Carers with no training, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_none import TrainingNone


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def training_none_text(report: TrainingNone) -> str:
    """Every active carer with nothing on the training record."""
    body = listing(
        report.rows,
        "Every active carer has training on record.",
        ["Carer"],
        lambda row: [row.carer_reference],
    )
    return (
        f"{body}\n  {report.carers} of {report.carers_on_books} active carers have no training "
        f"on record ({_share(report.share)} of the books)"
    )


def training_none_csv(report: TrainingNone) -> str:
    """The same rows as a file."""
    return csv_text(["carer_reference"], [[row.carer_reference] for row in report.rows])
