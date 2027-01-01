"""The handler for how often each carer's visits happen."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import carer_reliability as view_render
from rotessa.domain import carer_reliability as reliability_rules

register = common.window_table(
    "carer-reliability",
    "how often each carer's visits happen, and what the misses cost",
    reliability_rules.carer_reliability,
    view_render.carer_reliability_table,
)
