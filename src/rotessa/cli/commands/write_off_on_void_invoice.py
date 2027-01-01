"""The handler for write-offs booked against a void invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import write_off_on_void_invoice as view_render
from rotessa.domain import write_off_on_void_invoice as write_off_rules

register = common.window_table(
    "write-off-on-void-invoice",
    "which write-offs were booked against a void invoice",
    write_off_rules.write_off_on_void_invoice,
    view_render.write_off_on_void_invoice_table,
)
