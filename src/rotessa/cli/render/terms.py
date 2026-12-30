"""Contract terms, as a table and as a payload."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import table
from rotessa.store.terms import FunderTerms


def terms_payload(terms: FunderTerms) -> dict[str, object]:
    """One set of terms, as the JSON body a script reads."""
    return {
        "funder_id": terms.funder_id,
        "effective_from": terms.effective_from.isoformat(),
        "minimum_weekly_minutes": terms.minimum_weekly_minutes,
        "notice_days": terms.notice_days,
        "uplift_bp": terms.uplift_bp,
        "note": terms.note,
        "created_by": terms.created_by,
    }


def terms_text(terms: Sequence[FunderTerms], *, heading: str = "Terms in force") -> str:
    """A schedule of terms, oldest first."""
    if not terms:
        return "No terms agreed yet."
    rows = [
        [
            term.effective_from.isoformat(),
            f"{term.minimum_weekly_minutes // 60}h {term.minimum_weekly_minutes % 60:02d}m",
            f"{term.notice_days} days",
            f"{term.uplift_bp / 100:.1f}%",
            term.note or "-",
        ]
        for term in terms
    ]
    return heading + "\n" + table(["From", "Weekly floor", "Notice", "Uplift", "Note"], rows)
