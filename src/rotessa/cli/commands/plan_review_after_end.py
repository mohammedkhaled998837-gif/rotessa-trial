"""The handler for plans reviewed after they end."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import plan_review_after_end as view_render
from rotessa.domain import plan_review_after_end as review_rules

register = common.window_table(
    "plan-review-after-end",
    "which plans are reviewed after they have already ended",
    review_rules.plan_review_after_end,
    view_render.plan_review_after_end_table,
)
