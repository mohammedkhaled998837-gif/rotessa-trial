"""The handler for the absences that end before they start."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import absence_ends_early as view_render
from rotessa.domain import absence_ends_early as early_rules

register = common.window_table(
    "absence-ends-early",
    "which absences end before the day they start",
    early_rules.absence_ends_early,
    view_render.absence_ends_early_table,
)
