"""A contract's timeline, as text and as a payload."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.domain.contract_timeline import ContractTimeline


def timeline_payload(timeline: ContractTimeline) -> dict[str, object]:
    """The timeline, as the JSON body a script reads."""
    return {
        "funder_reference": timeline.funder_reference,
        "funder_name": timeline.funder_name,
        "entries": [
            {"day": entry.day.isoformat(), "kind": entry.kind, "detail": entry.detail}
            for entry in timeline.entries
        ],
        "last_rate_day": None
        if timeline.last_rate_day is None
        else timeline.last_rate_day.isoformat(),
        "last_terms_day": (
            None if timeline.last_terms_day is None else timeline.last_terms_day.isoformat()
        ),
        "stale_side": timeline.stale_side,
    }


def timeline_text(timeline: ContractTimeline) -> str:
    """Oldest first, so the last line is the contract as it stands."""
    body = listing(
        timeline.entries,
        f"{timeline.funder_reference} {timeline.funder_name}: nothing on the record yet.",
        ["From", "What", "Change"],
        lambda entry: [entry.day.isoformat(), entry.kind, entry.detail],
    )
    if timeline.stale_side is None:
        tail = "rate and terms have moved together, or one of them never has"
    else:
        tail = f"the {timeline.stale_side} has not moved since the other side last did"
    return f"{body}\n  {timeline.funder_reference} {timeline.funder_name}: {tail}"
