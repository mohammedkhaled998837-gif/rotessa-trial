"""The handler for what each client was billed month by month."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_billing_trend as view_render
from rotessa.domain import client_billing_trend as trend_rules

register = common.window_table(
    "client-billing-trend",
    "what each client was billed, month by month",
    trend_rules.client_billing_trend,
    view_render.client_billing_trend_table,
)
