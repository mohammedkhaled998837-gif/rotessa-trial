"""The handler for the supervisions recorded with no notes."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervision_no_notes as view_render
from rotessa.domain import supervision_no_notes as notes_rules

register = common.window_table(
    "supervision-no-notes",
    "which supervisions were recorded with no notes",
    notes_rules.supervision_no_notes,
    view_render.supervision_no_notes_table,
)
