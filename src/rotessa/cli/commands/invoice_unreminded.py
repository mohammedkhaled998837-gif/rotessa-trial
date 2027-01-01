"""The handler for the invoices that fell due unchased."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import invoice_unreminded as view_render
from rotessa.domain import invoice_unreminded as chase_rules

register = common.window_table(
    "invoice-unreminded",
    "which invoices fell due with no reminder sent",
    chase_rules.invoice_unreminded,
    view_render.invoice_unreminded_table,
)
