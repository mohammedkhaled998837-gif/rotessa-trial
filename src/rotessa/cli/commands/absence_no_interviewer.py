"""The handler for the interviews with nobody named."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import absence_no_interviewer as view_render
from rotessa.domain import absence_no_interviewer as name_rules

register = common.window_table(
    "absence-no-interviewer",
    "which return to work conversations name nobody who held them",
    name_rules.absence_no_interviewer,
    view_render.absence_no_interviewer_table,
)
