"""The handler for invoices whose lines add up to too much."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import invoice_line_over_total as view_render
from rotessa.domain import invoice_line_over_total as line_rules

register = common.window_table(
    "invoice-line-over-total",
    "which invoices bill more on their lines than their total",
    line_rules.invoice_line_over_total,
    view_render.invoice_line_over_total_table,
)
