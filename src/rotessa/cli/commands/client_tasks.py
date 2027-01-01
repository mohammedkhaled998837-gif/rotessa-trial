"""The handler for what each client's care consisted of."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_tasks as view_render
from rotessa.domain import client_tasks as task_rules

register = common.window_table(
    "client-tasks",
    "what each client's care consisted of",
    task_rules.client_tasks,
    view_render.client_tasks_table,
)
