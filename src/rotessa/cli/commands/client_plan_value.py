"""The handler for what each client's plan is worth a week."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_plan_value as view_render
from rotessa.domain import client_plan_value as value_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client plan value report."""
    parser = actions.add_parser("client-plan-value", help="what each client's plan is worth a week")
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_client_plan_value)


def handle_client_plan_value(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = value_rules.client_plan_value(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
                "weekly_minutes": row.weekly_minutes,
                "hourly_rate_cents": row.hourly_rate_cents,
                "weekly_value_cents": row.weekly_value_cents,
            }
            for row in report.rows
        ],
        view_render.client_plan_value_csv(report)
        if args.csv
        else view_render.client_plan_value_text(report),
    )
    return 0
