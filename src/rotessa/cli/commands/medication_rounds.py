"""The handler for the size of the medicine rounds."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import medication_rounds as view_render
from rotessa.domain import medication_rounds as round_rules

register = common.window_table(
    "medication-rounds",
    "how big the medicine rounds are",
    round_rules.medication_rounds,
    view_render.medication_rounds_table,
)
