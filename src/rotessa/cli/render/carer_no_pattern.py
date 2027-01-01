"""Carers with no pattern on file, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_no_pattern import CarerNoPattern


def carer_no_pattern_table(report: CarerNoPattern) -> ReportTable:
    """The carers, by reference."""
    return ReportTable(
        fields=["carer_reference", "carer_name", "contracted_minutes_per_week", "skills"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.contracted_minutes_per_week,
                row.skills,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Contracted hours", "Skills"],
        empty="Every active carer has recorded the days they cannot work.",
        total=(
            f"{report.carers} of {report.active_carers} active carers have no day they "
            f"cannot work on file, {report.contracted_minutes / 60:.1f} contracted hours a week"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                f"{row.contracted_minutes_per_week / 60:.1f}",
                str(row.skills),
            ]
            for row in report.rows
        ],
    )
