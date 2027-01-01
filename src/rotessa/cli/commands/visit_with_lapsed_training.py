"""The handler for the visits on lapsed training."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_with_lapsed_training as view_render
from rotessa.domain import visit_with_lapsed_training as training_rules

register = common.window_table(
    "visit-with-lapsed-training",
    "which delivered visits ran on training that had expired",
    training_rules.visit_with_lapsed_training,
    view_render.visit_with_lapsed_training_table,
)
