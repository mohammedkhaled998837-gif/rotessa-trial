"""One rule for the free text a person types into the record.

A note, a description of an incident and an assessment all have the same two
failure modes: nothing was typed, or a document was pasted. The rule and the
refusal live here so the four places that take free text cannot drift apart in
what they accept or in what they say when they say no.
"""

from __future__ import annotations

from rotessa.errors import InputError


def require_text(
    value: str,
    *,
    subject: str,
    maximum: int,
    empty_message: str,
    empty_hint: str | None = None,
    allow_empty: bool = False,
) -> str:
    """The text as typed, trimmed, or a refusal that says which rule it broke."""
    cleaned = value.strip()
    if not cleaned and allow_empty:
        return ""
    if not cleaned:
        raise InputError(empty_message, hint=empty_hint, context={"field": subject})
    if len(cleaned) > maximum:
        raise InputError(
            f"the {subject} is longer than {maximum} characters",
            context={"field": subject, "length": str(len(cleaned))},
        )
    return cleaned
