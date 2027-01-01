"""The handler for who is holding the supervision conversations."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervisor_load as view_render
from rotessa.domain import supervisor_load as load_rules

register = common.window_table(
    "supervisor-load",
    "who holds the supervision conversations",
    load_rules.supervisor_load,
    view_render.supervisor_load_table,
)
