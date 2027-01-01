"""The handler for how much training was completed by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import training_trend as view_render
from rotessa.domain import training_trend as trend_rules

register = common.window_table(
    "training-trend",
    "how much training was completed, month by month",
    trend_rules.training_trend,
    view_render.training_trend_table,
)
