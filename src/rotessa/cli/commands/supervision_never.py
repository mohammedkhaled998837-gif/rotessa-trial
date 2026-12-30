"""The handler for the active carers nobody has supervised."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_never as view_render
from rotessa.domain import supervision_never as never_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision never report."""
    parser = actions.add_parser(
        "supervision-never", help="which active carers have no supervision on record"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_supervision_never)


def handle_supervision_never(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = never_rules.supervision_never(ctx.database, as_of=as_of)
    ctx.emit(
        [{"carer_reference": row.carer_reference} for row in report.rows],
        view_render.supervision_never_csv(report)
        if args.csv
        else view_render.supervision_never_text(report),
    )
    return 0
