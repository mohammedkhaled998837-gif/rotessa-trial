"""The handler for what the active plans ask for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_mix as view_render
from rotessa.domain import plan_mix as mix_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan mix report."""
    parser = actions.add_parser("plan-mix", help="what the active plans ask for, by kind of care")
    common.add_csv(parser)
    common.add_json(parser)
    parser.set_defaults(handler=handle_plan_mix)


def handle_plan_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    mix = mix_rules.plan_mix(ctx.database)
    ctx.emit(
        [
            {
                "task": row.task,
                "clients": row.clients,
                "visits_a_week": row.visits_a_week,
                "minutes_a_week": row.minutes_a_week,
            }
            for row in mix.tasks
        ],
        view_render.plan_mix_csv(mix) if args.csv else view_render.plan_mix_text(mix),
    )
    return 0
