"""The handler for what an hour of care leaves after the pay."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import margin_per_hour as view_render
from rotessa.domain import margin_per_hour as hour_rules

register = common.window_table(
    "margin-per-hour",
    "what an hour of care leaves after the pay",
    hour_rules.margin_per_hour,
    view_render.margin_per_hour_table,
)
