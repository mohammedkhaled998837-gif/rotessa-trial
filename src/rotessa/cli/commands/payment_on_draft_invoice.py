"""The handler for payments received against a draft invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import payment_on_draft_invoice as view_render
from rotessa.domain import payment_on_draft_invoice as payment_rules

register = common.window_table(
    "payment-on-draft-invoice",
    "which payments were received against a draft invoice",
    payment_rules.payment_on_draft_invoice,
    view_render.payment_on_draft_invoice_table,
)
