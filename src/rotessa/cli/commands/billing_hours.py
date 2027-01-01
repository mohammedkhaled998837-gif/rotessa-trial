"""The handler for the hours delivered against the hours billed."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import billing_hours as view_render
from rotessa.domain import billing_hours as hours_rules

register = common.window_table(
    "billing-hours",
    "the hours delivered against the hours billed",
    hours_rules.billing_hours,
    view_render.billing_hours_table,
)
