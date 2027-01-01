"""The handler for how much of the rota each contract carried by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import funder_hours_trend as view_render
from rotessa.domain import funder_hours_trend as trend_rules

register = common.window_table(
    "funder-hours-trend",
    "how much of the rota each contract carried, month by month",
    trend_rules.funder_hours_trend,
    view_render.funder_hours_trend_table,
)
