"""The length of the visits delivered, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_lengths import LengthShape


def visit_lengths_text(shape: LengthShape) -> str:
    """Each length band, shortest first, with its share of the booked minutes."""
    body = listing(
        shape.bands,
        "No completed visit in the window.",
        ["Length", "Visits", "Hours", "Share"],
        lambda band: [
            band.band,
            str(band.visits),
            f"{band.minutes // 60}.{band.minutes % 60:02d}",
            f"{shape.share_bp(band) / 100:.1f}%",
        ],
    )
    hours = f"{shape.minutes // 60}h {shape.minutes % 60:02d}m"
    return f"{body}\n  {shape.visits} visits, {hours} booked"


def visit_lengths_csv(shape: LengthShape) -> str:
    """The same rows as a file, one band each."""
    return csv_text(
        ["band", "visits", "minutes", "share_bp"],
        [
            [band.band, str(band.visits), str(band.minutes), str(shape.share_bp(band))]
            for band in shape.bands
        ],
    )
