"""The handler for notes recorded on a cancelled visit."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_note_on_cancelled_visit as view_render
from rotessa.domain import visit_note_on_cancelled_visit as note_rules

register = common.window_table(
    "visit-note-on-cancelled-visit",
    "which notes were recorded on a visit that was cancelled",
    note_rules.visit_note_on_cancelled_visit,
    view_render.visit_note_on_cancelled_visit_table,
)
