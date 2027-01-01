"""The handler for the care that ran over and was never billed."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_overruns as view_render
from rotessa.domain import visit_overruns as overrun_rules

register = common.window_table(
    "visit-overruns",
    "visits that ran over their booking, and the unbilled care",
    overrun_rules.visit_overruns,
    view_render.visit_overruns_table,
)
