"""Who has been away, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_by_carer import CarerAbsence


def absence_by_carer_text(rows: Sequence[CarerAbsence]) -> str:
    """Each carer's spells and the days they cost, the most spells first."""
    body = listing(
        rows,
        "No carer was away in the window.",
        ["Carer", "Spells", "Days", "Days a spell"],
        lambda row: [
            row.carer_reference,
            str(row.spells),
            str(row.days),
            str(row.average_spell_days),
        ],
    )
    return f"{body}\n  {sum(row.days for row in rows)} days across {len(rows)} carers"


def absence_by_carer_csv(rows: Sequence[CarerAbsence]) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "spells", "days", "average_spell_days"],
        [
            [
                row.carer_reference,
                str(row.spells),
                str(row.days),
                str(row.average_spell_days),
            ]
            for row in rows
        ],
    )
