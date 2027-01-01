"""The handler for the supervisions recorded after a carer left."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervision_after_carer_left as view_render
from rotessa.domain import supervision_after_carer_left as left_rules

register = common.window_table(
    "supervision-after-carer-left",
    "which supervisions belong to a carer who has left",
    left_rules.supervision_after_carer_left,
    view_render.supervision_after_carer_left_table,
)
