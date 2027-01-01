"""The handler for how much care each client had by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_hours_trend as view_render
from rotessa.domain import client_hours_trend as trend_rules

register = common.window_table(
    "client-hours-trend",
    "how much care each client had, month by month",
    trend_rules.client_hours_trend,
    view_render.client_hours_trend_table,
)
