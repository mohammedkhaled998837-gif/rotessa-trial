"""The handler for how long clients wait for their first visit."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import onboarding_wait as view_render
from rotessa.domain import onboarding_wait as wait_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the onboarding wait report."""
    parser = actions.add_parser(
        "onboarding-wait", help="how long clients wait between a plan starting and a first visit"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_csv(parser)
    common.add_json(parser)
    parser.set_defaults(handler=handle_onboarding_wait)


def handle_onboarding_wait(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = wait_rules.onboarding_wait(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "plan_started": row.plan_started_on.isoformat(),
                "first_visit": None
                if row.first_visit_on is None
                else row.first_visit_on.isoformat(),
                "waiting_days": row.waiting_days,
            }
            for row in rows
        ],
        view_render.onboarding_wait_csv(rows)
        if args.csv
        else view_render.onboarding_wait_text(rows),
    )
    return 0
