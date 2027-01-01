"""The handler for what each contract made by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import funder_margin_trend as view_render
from rotessa.domain import funder_margin_trend as trend_rules

register = common.window_table(
    "funder-margin-trend",
    "what each contract made, month by month",
    trend_rules.funder_margin_trend,
    view_render.funder_margin_trend_table,
)
