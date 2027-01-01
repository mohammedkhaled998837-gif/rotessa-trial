"""The handler for instalments still scheduled on a void invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import instalment_on_void_invoice as view_render
from rotessa.domain import instalment_on_void_invoice as instalment_rules

register = common.window_table(
    "instalment-on-void-invoice",
    "which instalments are still scheduled on a void invoice",
    instalment_rules.instalment_on_void_invoice,
    view_render.instalment_on_void_invoice_table,
)
