"""The handler for what was given up on by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import write_off_trend as view_render
from rotessa.domain import write_off_trend as trend_rules

register = common.window_table(
    "write-off-trend",
    "what was given up on, month by month",
    trend_rules.write_off_trend,
    view_render.write_off_trend_table,
)
