"""The handler for the absences with no reason."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_no_reason as view_render
from rotessa.domain import absence_no_reason as reason_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence no reason report."""
    parser = common.add_window(
        actions,
        "absence-no-reason",
        "which absences carry no reason",
        handle_absence_no_reason,
    )
    common.add_csv(parser)


def handle_absence_no_reason(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reason_rules.absence_no_reason(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "kind": row.kind,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": None if row.ends_on is None else row.ends_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.absence_no_reason_csv(report)
        if args.csv
        else view_render.absence_no_reason_text(report),
    )
    return 0
