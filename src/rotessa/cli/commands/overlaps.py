"""The handler for visits one carer is booked on at the same time."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import overlaps as view_render
from rotessa.domain import overlaps as overlap_rules

register = common.window_table(
    "overlaps",
    "visits one carer is booked on at the same time",
    overlap_rules.overlaps,
    view_render.overlaps_table,
)
