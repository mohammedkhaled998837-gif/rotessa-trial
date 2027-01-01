"""The handler for how late care plan reviews happen."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import review_lag as view_render
from rotessa.domain import review_lag as lag_rules

register = common.window_table(
    "review-lag",
    "how late care plan reviews actually happen",
    lag_rules.review_lag,
    view_render.review_lag_table,
)
