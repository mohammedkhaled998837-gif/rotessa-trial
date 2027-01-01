"""The handler for invoice lines that bill a paused client."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import invoice_line_over_pause as view_render
from rotessa.domain import invoice_line_over_pause as line_rules

register = common.window_table(
    "invoice-line-over-pause",
    "which lines charge for care delivered during a pause",
    line_rules.invoice_line_over_pause,
    view_render.invoice_line_over_pause_table,
)
