"""The handler for the carers rostered past their contract."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_overtime as view_render
from rotessa.domain import carer_overtime as overtime_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer overtime report."""
    parser = common.add_window(
        actions,
        "carer-overtime",
        "which carers were rostered past their contracted hours, and by how much",
        handle_carer_overtime,
    )
    common.add_csv(parser)


def handle_carer_overtime(ctx: CliContext, args: argparse.Namespace) -> int:
    report = overtime_rules.carer_overtime(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "booked_minutes": row.booked_minutes,
                "contracted_minutes": row.contracted_minutes,
                "over_minutes": row.over_minutes,
            }
            for row in report.rows
        ],
        view_render.carer_overtime_csv(report)
        if args.csv
        else view_render.carer_overtime_text(report),
    )
    return 0
