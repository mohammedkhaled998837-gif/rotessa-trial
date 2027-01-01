"""The handler for visits booked on a day their carer cannot work."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_on_carer_unavailability as view_render
from rotessa.domain import visit_on_carer_unavailability as unavailability_rules

register = common.window_table(
    "visit-on-carer-unavailability",
    "which visits are booked on a day their carer cannot work",
    unavailability_rules.visit_on_carer_unavailability,
    view_render.visit_on_carer_unavailability_table,
)
