"""The handler for invoices written off past their total."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import write_off_over_total as view_render
from rotessa.domain import write_off_over_total as write_off_rules

register = common.window_table(
    "write-off-over-total",
    "which invoices were written off for more than they ask for",
    write_off_rules.write_off_over_total,
    view_render.write_off_over_total_table,
)
