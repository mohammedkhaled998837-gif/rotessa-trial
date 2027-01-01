"""The handler for the active carers with nothing in the window."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import carer_idle as view_render
from rotessa.domain import carer_idle as idle_rules

register = common.window_table(
    "carer-idle",
    "which active carers had no visit at all in the window",
    idle_rules.carer_idle,
    view_render.carer_idle_table,
)
