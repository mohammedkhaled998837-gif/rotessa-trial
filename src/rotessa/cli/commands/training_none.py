"""The handler for the carers with no training at all."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_none as view_render
from rotessa.domain import training_none as none_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training none report."""
    parser = actions.add_parser(
        "training-none", help="which active carers have no training on record at all"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_training_none)


def handle_training_none(ctx: CliContext, args: argparse.Namespace) -> int:
    report = none_rules.training_none(ctx.database)
    ctx.emit(
        [{"carer_reference": row.carer_reference} for row in report.rows],
        view_render.training_none_csv(report)
        if args.csv
        else view_render.training_none_text(report),
    )
    return 0
