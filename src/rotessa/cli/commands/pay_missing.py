"""The handler for the carers left off a pay run."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import pay_missing as view_render
from rotessa.domain import pay_missing as missing_rules

register = common.window_table(
    "pay-missing",
    "which carers with delivered care have no pay line",
    missing_rules.pay_missing,
    view_render.pay_missing_table,
)
