"""One spelling for a task, so the reports do not split it.

A task is free text because a care plan says "personal care", "medication prompt", "sit overnight"
and the list is not closed. Free text that is grouped by, though, splits on the desk's typing:
"personal care" and "personal_care" are the same work and two groups, and every report that says
what a task costs then halves its own answer.

The normal form is lower case, one underscore between words, no surrounding space. It is applied
where a task is written, which is the only place that can keep the whole table in one spelling.
"""

from __future__ import annotations

import re

_SPACES = re.compile(r"[\s_]+")


def normalise_task(text: str) -> str:
    """A task in the spelling every report groups by."""
    return _SPACES.sub("_", text.strip().lower()).strip("_")
