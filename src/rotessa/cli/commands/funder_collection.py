"""The handler for how much of each funder's billing arrived."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import funder_collection as view_render
from rotessa.domain import funder_collection as collection_rules

register = common.window_table(
    "funder-collection",
    "how much of each funder's billing arrived",
    collection_rules.funder_collection,
    view_render.funder_collection_table,
)
