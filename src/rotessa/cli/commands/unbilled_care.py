"""The handler for care that reached a client and never reached an invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import unbilled_care as view_render
from rotessa.domain import unbilled_care as unbilled_rules

register = common.window_table(
    "unbilled-care",
    "care that reached a client and never reached an invoice",
    unbilled_rules.unbilled_care,
    view_render.unbilled_care_table,
)
