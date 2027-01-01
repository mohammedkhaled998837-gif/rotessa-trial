"""The handler for the complaints about clients who have left."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import complaint_after_client_left as view_render
from rotessa.domain import complaint_after_client_left as left_rules

register = common.window_table(
    "complaint-after-client-left",
    "which complaints are about a client whose care has ended",
    left_rules.complaint_after_client_left,
    view_render.complaint_after_client_left_table,
)
