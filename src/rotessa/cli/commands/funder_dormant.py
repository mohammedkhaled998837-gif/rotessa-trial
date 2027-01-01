"""The handler for the funders with nothing issued."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import funder_dormant as view_render
from rotessa.domain import funder_dormant as dormant_rules

register = common.window_table(
    "funder-dormant",
    "which funders had no invoice issued in the window",
    dormant_rules.funder_dormant,
    view_render.funder_dormant_table,
)
