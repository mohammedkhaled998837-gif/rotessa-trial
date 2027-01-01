"""The handler for the visits that fall inside a pause."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_during_pause as view_render
from rotessa.domain import visit_during_pause as pause_rules

register = common.window_table(
    "visit-during-pause",
    "which visits fall inside a pause on the client's care",
    pause_rules.visit_during_pause,
    view_render.visit_during_pause_table,
)
