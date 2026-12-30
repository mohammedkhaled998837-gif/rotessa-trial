"""The handler for the overlapping absences."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_overlap as view_render
from rotessa.domain import absence_overlap as overlap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence overlap report."""
    parser = actions.add_parser(
        "absence-overlap", help="which carers are away twice on the same days"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_absence_overlap)


def handle_absence_overlap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = overlap_rules.absence_overlap(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "first_kind": row.first_kind,
                "first_start": row.first_start.isoformat(),
                "first_end": "" if row.first_end is None else row.first_end.isoformat(),
                "second_kind": row.second_kind,
                "second_start": row.second_start.isoformat(),
                "second_end": "" if row.second_end is None else row.second_end.isoformat(),
            }
            for row in report.rows
        ],
        view_render.absence_overlap_csv(report)
        if args.csv
        else view_render.absence_overlap_text(report),
    )
    return 0
