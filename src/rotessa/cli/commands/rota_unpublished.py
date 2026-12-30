"""The handler for the weeks of rota never sent to the carers."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import rota_unpublished as view_render
from rotessa.domain import rota_unpublished as publish_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unpublished rota report."""
    parser = actions.add_parser("rota-unpublished", help="which weeks ahead were never published")
    parser.add_argument("--as-of", type=common.iso_date)
    parser.add_argument("--weeks", type=int, default=publish_rules.DEFAULT_WEEKS)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_rota_unpublished)


def handle_rota_unpublished(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = publish_rules.rota_unpublished(ctx.database, as_of=as_of, weeks=args.weeks)
    ctx.emit(
        [
            {
                "week_start": row.week_start.isoformat(),
                "week_end": row.week_end.isoformat(),
                "visits": row.visits,
                "unassigned": row.unassigned,
            }
            for row in report.rows
        ],
        view_render.rota_unpublished_csv(report)
        if args.csv
        else view_render.rota_unpublished_text(report),
    )
    return 0
