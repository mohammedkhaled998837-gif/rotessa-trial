"""The handler for the complaints with no client attached."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import complaint_no_client as view_render
from rotessa.domain import complaint_no_client as client_rules

register = common.window_table(
    "complaint-no-client",
    "which complaints name no client",
    client_rules.complaint_no_client,
    view_render.complaint_no_client_table,
)
