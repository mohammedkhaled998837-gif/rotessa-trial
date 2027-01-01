"""The handler for what care the agency won in the window."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import new_business as view_render
from rotessa.domain import new_business as business_rules

register = common.window_table(
    "new-business",
    "what care the agency won in the window",
    business_rules.new_business,
    view_render.new_business_table,
)
