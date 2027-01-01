"""The handler for care plans that end before they start."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import plan_ends_early as view_render
from rotessa.domain import plan_ends_early as plan_rules

register = common.window_table(
    "plan-ends-early",
    "which care plans end before they start",
    plan_rules.plan_ends_early,
    view_render.plan_ends_early_table,
)
