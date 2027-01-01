"""The handler for the complaints whose dates run backwards."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import complaint_out_of_order as view_render
from rotessa.domain import complaint_out_of_order as order_rules

register = common.window_table(
    "complaint-out-of-order",
    "which complaints have dates that run backwards",
    order_rules.complaint_out_of_order,
    view_render.complaint_out_of_order_table,
)
