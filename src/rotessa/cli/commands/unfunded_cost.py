"""The handler for the care beyond each cap, priced."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import unfunded_cost as view_render
from rotessa.domain import unfunded_cost as cost_rules

register = common.window_table(
    "unfunded-cost",
    "what the care beyond each cap was worth",
    cost_rules.unfunded_cost,
    view_render.unfunded_cost_table,
)
