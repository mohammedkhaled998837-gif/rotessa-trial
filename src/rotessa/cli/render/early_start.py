"""Visits that began before their window opened, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.early_start import EarlyStart


def early_start_text(rows: list[EarlyStart]) -> str:
    """The earliest starts first."""
    body = listing(
        rows,
        "Every visit began inside its window.",
        ["Visit", "Client", "Carer", "Date", "Window", "Started", "Early"],
        lambda row: [
            row.visit_id,
            row.client_reference,
            row.carer_reference,
            row.visit_date.isoformat(),
            row.window,
            f"{row.started_at_minute // 60:02d}:{row.started_at_minute % 60:02d}",
            str(row.early_minutes),
        ],
    )
    early = sum(row.early_minutes for row in rows)
    return f"{body}\n  {len(rows)} visits started early, {early} minutes in all"


def early_start_csv(rows: list[EarlyStart]) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "visit_id",
            "client_reference",
            "carer_reference",
            "visit_date",
            "window",
            "started_at_minute",
            "early_minutes",
        ],
        [
            [
                row.visit_id,
                row.client_reference,
                row.carer_reference,
                row.visit_date.isoformat(),
                row.window,
                str(row.started_at_minute),
                str(row.early_minutes),
            ]
            for row in rows
        ],
    )
