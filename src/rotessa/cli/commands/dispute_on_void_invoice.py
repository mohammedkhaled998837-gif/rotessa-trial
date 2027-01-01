"""The handler for disputes opened on a void invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import dispute_on_void_invoice as view_render
from rotessa.domain import dispute_on_void_invoice as dispute_rules

register = common.window_table(
    "dispute-on-void-invoice",
    "which queries are held against a void invoice",
    dispute_rules.dispute_on_void_invoice,
    view_render.dispute_on_void_invoice_table,
)
