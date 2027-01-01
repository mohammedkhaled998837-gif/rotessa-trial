"""The handler for what happened to the doses that were due."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import medication_outcomes as view_render
from rotessa.domain import medication_outcomes as outcome_rules

register = common.window_table(
    "medication-outcomes",
    "what happened to the doses that were due",
    outcome_rules.medication_outcomes,
    view_render.medication_outcomes_table,
)
