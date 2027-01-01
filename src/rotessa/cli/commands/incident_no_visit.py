"""The handler for the incidents with no visit."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_no_visit as view_render
from rotessa.domain import incident_no_visit as link_rules

register = common.window_table(
    "incident-no-visit",
    "which incidents are tied to no visit",
    link_rules.incident_no_visit,
    view_render.incident_no_visit_table,
)
