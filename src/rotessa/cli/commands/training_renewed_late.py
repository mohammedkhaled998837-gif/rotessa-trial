"""The handler for the late training renewals."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import training_renewed_late as view_render
from rotessa.domain import training_renewed_late as renewal_rules

register = common.window_table(
    "training-renewed-late",
    "which courses were renewed only after the old certificate expired",
    renewal_rules.training_renewed_late,
    view_render.training_renewed_late_table,
)
