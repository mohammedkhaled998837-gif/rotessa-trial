"""The handler for the visits booked to an absent carer."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_during_absence as view_render
from rotessa.domain import visit_during_absence as clash_rules

register = common.window_table(
    "visit-during-absence",
    "which visits are booked to a carer who was away that day",
    clash_rules.visit_during_absence,
    view_render.visit_during_absence_table,
)
