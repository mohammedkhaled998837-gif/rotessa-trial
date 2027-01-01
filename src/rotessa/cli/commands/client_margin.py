"""The handler for what each client makes, once the pay is taken off."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_margin as view_render
from rotessa.domain import client_margin as margin_rules

register = common.window_table(
    "client-margin",
    "what each client makes once the pay is off",
    margin_rules.client_margin,
    view_render.client_margin_table,
)
