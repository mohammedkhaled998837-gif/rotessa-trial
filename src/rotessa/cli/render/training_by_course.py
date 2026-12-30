"""How many carers hold each course, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_by_course import CourseCoverage


def training_by_course_text(rows: Sequence[CourseCoverage]) -> str:
    """Each course with the carers current on it and the ones who are not."""
    body = listing(
        rows,
        "No carer is on the books.",
        ["Course", "Current", "Expiring", "Expired", "Missing", "Covered"],
        lambda row: [
            row.course,
            str(row.current),
            str(row.expiring),
            str(row.expired),
            str(row.missing),
            f"{row.covered_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  {sum(row.lapsed for row in rows)} carer courses to redo"


def training_by_course_csv(rows: Sequence[CourseCoverage]) -> str:
    """The same rows as a file, one course each."""
    return csv_text(
        ["course", "current", "expiring", "expired", "missing", "covered_percent"],
        [
            [
                row.course,
                str(row.current),
                str(row.expiring),
                str(row.expired),
                str(row.missing),
                f"{row.covered_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
