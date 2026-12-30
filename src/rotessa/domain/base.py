"""What every domain module starts from: the clock, the journal, the refusals.

A domain module opens with the same five imports in the same order, which said
nothing about the module and made every one of them look like every other. They
come from here instead: one place to see what the domain is allowed to reach
for, and one place to change when it gains or loses a primitive.
"""

from __future__ import annotations

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.text import require_text
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.ids import new_id

__all__ = [
    "Clock",
    "DuplicateError",
    "InputError",
    "RuleError",
    "journal",
    "new_id",
    "require_text",
]
