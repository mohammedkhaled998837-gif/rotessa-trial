"""Notice on a contract, as text and as a payload."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, table
from rotessa.domain.notice import EndingContract
from rotessa.store.notices import FunderNotice


def notice_payload(notice: FunderNotice) -> dict[str, object]:
    """One notice, as the JSON body a script reads."""
    return {
        "funder_id": notice.funder_id,
        "served_on": notice.served_on.isoformat(),
        "notice_days": notice.notice_days,
        "ends_on": notice.ends_on.isoformat(),
        "note": notice.note,
        "created_by": notice.created_by,
        "withdrawn_on": None if notice.withdrawn_on is None else notice.withdrawn_on.isoformat(),
        "withdrawn_by": notice.withdrawn_by,
    }


def notices_text(notices: Sequence[FunderNotice], *, heading: str = "Notice served") -> str:
    """The notices on one contract, oldest first."""
    if not notices:
        return "No notice has been served on this contract."
    rows = [
        [
            notice.served_on.isoformat(),
            f"{notice.notice_days} days",
            notice.ends_on.isoformat(),
            notice.note or "-",
            "withdrawn" if notice.withdrawn else "standing",
        ]
        for notice in notices
    ]
    return heading + "\n" + table(["Served", "Notice", "Ends", "Note", "State"], rows)


def ending_text(rows: Sequence[EndingContract]) -> str:
    """Contracts ending in a window, soonest first."""
    body = listing(
        rows,
        "No contract ends in that window.",
        ["Funder", "Name", "Served", "Notice", "Ends", "Clients", "Booked after"],
        lambda row: [
            row.funder_reference,
            row.funder_name,
            row.served_on.isoformat(),
            f"{row.notice_days} days",
            row.ends_on.isoformat(),
            str(row.clients),
            str(row.visits_after),
        ],
    )
    return f"{body}\n  {len(rows)} contracts end in that window"
