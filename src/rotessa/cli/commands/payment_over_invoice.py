"""The handler for invoices that took more than they ask for."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import payment_over_invoice as view_render
from rotessa.domain import payment_over_invoice as over_rules

register = common.window_table(
    "payment-over-invoice",
    "which invoices took more money than they ask for",
    over_rules.payment_over_invoice,
    view_render.payment_over_invoice_table,
)
