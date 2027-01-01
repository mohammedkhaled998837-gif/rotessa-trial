"""The handler for incidents closed with no closing day."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_closed_no_date as view_render
from rotessa.domain import incident_closed_no_date as closed_rules

register = common.window_table(
    "incident-closed-no-date",
    "which closed incidents record no closing day",
    closed_rules.incident_closed_no_date,
    view_render.incident_closed_no_date_table,
)
