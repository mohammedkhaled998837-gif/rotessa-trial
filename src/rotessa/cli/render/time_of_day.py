"""The shape of the day in care, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.time_of_day import DayBand, DayShape


def time_of_day_text(shape: DayShape) -> str:
    """Each part of the day, from the night round to the evening."""
    body = listing(
        shape.bands,
        "No care in the window.",
        ["Part of day", "Visits", "Hours", "Share"],
        lambda band: [
            band.band,
            str(band.visits),
            f"{band.minutes // 60}.{band.minutes % 60:02d}",
            f"{shape.share_bp(band) / 100:.1f}%",
        ],
    )
    hours = f"{shape.minutes // 60}h {shape.minutes % 60:02d}m"
    return f"{body}\n  {shape.visits} visits, {hours} in the window"


def time_of_day_csv(bands: Sequence[DayBand], shape: DayShape) -> str:
    """The same rows as a file, one part of the day each."""
    return csv_text(
        ["band", "visits", "minutes", "share_bp"],
        [
            [band.band, str(band.visits), str(band.minutes), str(shape.share_bp(band))]
            for band in bands
        ],
    )
