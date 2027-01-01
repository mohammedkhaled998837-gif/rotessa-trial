"""The handler for refunds sent back against a void invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import refund_on_void_invoice as view_render
from rotessa.domain import refund_on_void_invoice as refund_rules

register = common.window_table(
    "refund-on-void-invoice",
    "withdrawn invoices with unmatched refunds",
    refund_rules.refund_on_void_invoice,
    view_render.refund_on_void_invoice_table,
)
