"""The handler for the carers supervised twice on one day."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervision_same_day as view_render
from rotessa.domain import supervision_same_day as same_day_rules

register = common.window_table(
    "supervision-same-day",
    "which carers are supervised twice on one day",
    same_day_rules.supervision_same_day,
    view_render.supervision_same_day_table,
)
