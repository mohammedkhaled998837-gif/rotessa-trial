"""The handler for courses recorded on a day the carer was away."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import training_during_absence as view_render
from rotessa.domain import training_during_absence as training_rules

register = common.window_table(
    "training-during-absence",
    "which courses were recorded on a day the carer was away",
    training_rules.training_during_absence,
    view_render.training_during_absence_table,
)
