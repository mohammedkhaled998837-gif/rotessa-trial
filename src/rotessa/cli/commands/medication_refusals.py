"""The handler for which clients refuse their medicine."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import medication_refusals as view_render
from rotessa.domain import medication_refusals as refusal_rules

register = common.window_table(
    "medication-refusals",
    "which clients refuse their medicine, and how often",
    refusal_rules.medication_refusals,
    view_render.medication_refusals_table,
)
