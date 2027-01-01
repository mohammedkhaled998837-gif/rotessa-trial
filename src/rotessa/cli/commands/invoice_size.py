"""The handler for the size of the invoices issued."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import invoice_size as view_render
from rotessa.domain import invoice_size as size_rules

register = common.window_table(
    "invoice-size",
    "how the invoices issued are shaped",
    size_rules.invoice_size,
    view_render.invoice_size_table,
)
