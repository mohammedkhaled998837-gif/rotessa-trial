"""The handler for the visits with no task."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_no_task as view_render
from rotessa.domain import visit_no_task as task_rules

register = common.window_table(
    "visit-no-task",
    "which rostered visits say nothing about what the carer is there to do",
    task_rules.visit_no_task,
    view_render.visit_no_task_table,
)
