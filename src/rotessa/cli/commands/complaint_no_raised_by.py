"""The handler for the complaints with nobody attached."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import complaint_no_raised_by as view_render
from rotessa.domain import complaint_no_raised_by as raiser_rules

register = common.window_table(
    "complaint-no-raised-by",
    "which complaints do not say who raised them",
    raiser_rules.complaint_no_raised_by,
    view_render.complaint_no_raised_by_table,
)
