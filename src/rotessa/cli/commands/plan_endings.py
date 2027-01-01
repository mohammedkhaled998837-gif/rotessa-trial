"""The handler for care that ends in the window."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import plan_endings as view_render
from rotessa.domain import plan_endings as ending_rules

register = common.window_table(
    "plan-endings",
    "the care that ends in the window, and the billing it takes with it",
    ending_rules.plan_endings,
    view_render.plan_endings_table,
)
