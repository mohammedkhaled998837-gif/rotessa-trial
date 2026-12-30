"""The handler for what the delivered care consisted of."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import task_mix as view_render
from rotessa.domain import task_mix as mix_rules


def handle_task_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    mix = mix_rules.task_mix(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "minutes": mix.minutes,
            "visits": mix.visits,
            "tasks": [
                {
                    "task": task.task,
                    "visits": task.visits,
                    "minutes": task.minutes,
                    "share_bp": task.share_bp,
                }
                for task in mix.tasks
            ],
        },
        view_render.task_mix_csv(mix) if args.csv else view_render.task_mix_text(mix),
    )
    return 0
