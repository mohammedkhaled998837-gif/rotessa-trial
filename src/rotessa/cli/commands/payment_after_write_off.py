"""The handler for payments received after the balance was written off."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import payment_after_write_off as view_render
from rotessa.domain import payment_after_write_off as payment_rules

register = common.window_table(
    "payment-after-write-off",
    "which payments arrived after the balance was written off",
    payment_rules.payment_after_write_off,
    view_render.payment_after_write_off_table,
)
