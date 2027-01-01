"""The handler for what each contract actually makes."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import funder_margin as view_render
from rotessa.domain import funder_margin as margin_rules

register = common.window_table(
    "funder-margin",
    "what each contract makes",
    margin_rules.funder_margin,
    view_render.funder_margin_table,
)
