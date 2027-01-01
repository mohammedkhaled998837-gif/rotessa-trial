"""The handler for the supervisions with nobody named."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervision_no_supervisor as view_render
from rotessa.domain import supervision_no_supervisor as name_rules

register = common.window_table(
    "supervision-no-supervisor",
    "which supervisions name nobody who held them",
    name_rules.supervision_no_supervisor,
    view_render.supervision_no_supervisor_table,
)
