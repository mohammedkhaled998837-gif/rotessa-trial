"""The handler for the supervisions with a next date that runs backwards."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervision_next_due_early as view_render
from rotessa.domain import supervision_next_due_early as due_rules

register = common.window_table(
    "supervision-next-due-early",
    "which supervisions ask for the next session before the one recorded",
    due_rules.supervision_next_due_early,
    view_render.supervision_next_due_early_table,
)
