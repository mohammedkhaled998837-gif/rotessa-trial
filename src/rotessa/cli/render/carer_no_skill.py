"""Carers with no skill, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_no_skill import CarerNoSkill


def carer_no_skill_text(report: CarerNoSkill) -> str:
    """By reference."""
    body = listing(
        report.rows,
        "Every active carer holds a skill.",
        ["Carer", "Name"],
        lambda row: [row.carer_reference, row.carer_name],
    )
    return (
        f"{body}\n  {report.carers} of {report.active_carers} active carers hold no skill "
        f"({report.share}%)"
    )


def carer_no_skill_csv(report: CarerNoSkill) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name"],
        [[row.carer_reference, row.carer_name] for row in report.rows],
    )
