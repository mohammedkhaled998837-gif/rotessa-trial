"""A planned contract uplift, as text and as a payload."""

from __future__ import annotations

from rotessa.domain.uplift import UpliftStep


def uplift_payload(step: UpliftStep) -> dict[str, object]:
    """The plan, as the JSON body a script reads."""
    return {
        "funder_reference": step.funder_reference,
        "funder_name": step.funder_name,
        "from": step.from_day.isoformat(),
        "uplift_bp": step.uplift_bp,
        "old_cents": step.old_cents,
        "new_cents": step.new_cents,
        "change_cents": step.change_cents,
    }


def uplift_text(step: UpliftStep, *, applied: bool) -> str:
    """One line of arithmetic and, when it was written, the day it starts."""
    verb = "rate from" if applied else "would be, from"
    return (
        f"{step.funder_reference} {step.funder_name}: {step.uplift_bp / 100:.2f}% on "
        f"{step.old_cents / 100:.2f} gives {step.new_cents / 100:.2f} an hour, "
        f"{verb} {step.from_day.isoformat()} "
        f"({step.change_cents / 100:+.2f} an hour)"
    )
