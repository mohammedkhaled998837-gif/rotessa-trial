"""Carers with no skill, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_no_skill import CarerNoSkill


def carer_no_skill_table(report: CarerNoSkill) -> ReportTable:
    """By reference."""
    return ReportTable(
        fields=["carer_reference", "carer_name"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name"],
        empty="Every active carer holds a skill.",
        total=(
            f"{report.carers} of {report.active_carers} active carers hold no skill "
            f"({report.share}%)"
        ),
    )
