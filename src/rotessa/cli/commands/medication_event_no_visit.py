"""The handler for the doses with no visit."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import medication_event_no_visit as view_render
from rotessa.domain import medication_event_no_visit as dose_rules

register = common.window_table(
    "medication-event-no-visit",
    "which doses are recorded with no visit behind them",
    dose_rules.medication_event_no_visit,
    view_render.medication_event_no_visit_table,
)
