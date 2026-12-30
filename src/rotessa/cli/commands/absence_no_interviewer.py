"""The handler for the interviews with nobody named."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_no_interviewer as view_render
from rotessa.domain import absence_no_interviewer as name_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence no interviewer report."""
    parser = common.add_window(
        actions,
        "absence-no-interviewer",
        "which return to work conversations name nobody who held them",
        handle_absence_no_interviewer,
    )
    common.add_csv(parser)


def handle_absence_no_interviewer(ctx: CliContext, args: argparse.Namespace) -> int:
    report = name_rules.absence_no_interviewer(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "starts_on": row.starts_on.isoformat(),
                "ended_on": row.ended_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.absence_no_interviewer_csv(report)
        if args.csv
        else view_render.absence_no_interviewer_text(report),
    )
    return 0
