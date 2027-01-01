"""The handler for courses that ran out before they were completed."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import training_expired_before_completion as view_render
from rotessa.domain import training_expired_before_completion as training_rules

register = common.window_table(
    "training-expired-before-completion",
    "which courses ran out before they were completed",
    training_rules.training_expired_before_completion,
    view_render.training_expired_before_completion_table,
)
