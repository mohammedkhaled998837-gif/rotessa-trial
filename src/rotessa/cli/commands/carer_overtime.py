"""The handler for the carers rostered past their contract."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import carer_overtime as view_render
from rotessa.domain import carer_overtime as overtime_rules

register = common.window_table(
    "carer-overtime",
    "which carers were rostered past their contracted hours, and by how much",
    overtime_rules.carer_overtime,
    view_render.carer_overtime_table,
)
