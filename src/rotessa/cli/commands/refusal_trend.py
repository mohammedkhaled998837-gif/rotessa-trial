"""The handler for how often medicine was refused by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import refusal_trend as view_render
from rotessa.domain import refusal_trend as trend_rules

register = common.window_table(
    "refusal-trend",
    "how often medicine was refused, month by month",
    trend_rules.refusal_trend,
    view_render.refusal_trend_table,
)
