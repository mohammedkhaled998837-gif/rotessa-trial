"""The handler for what kind of care each carer delivers."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import carer_tasks as view_render
from rotessa.domain import carer_tasks as task_rules

register = common.window_table(
    "carer-tasks",
    "what kind of care each carer delivers",
    task_rules.carer_tasks,
    view_render.carer_tasks_table,
)
