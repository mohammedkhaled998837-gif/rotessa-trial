"""The handler for the carers who are away now."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_open as view_render
from rotessa.domain import absence_open as open_rules


def handle_absence_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = open_rules.absence_open(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "starts_on": row.starts_on.isoformat(),
                "days_away": row.days_away,
                "return_to_work_on": (
                    None if row.return_to_work_on is None else row.return_to_work_on.isoformat()
                ),
            }
            for row in report.rows
        ],
        view_render.absence_open_csv(report) if args.csv else view_render.absence_open_text(report),
    )
    return 0


register = common.report(
    "absence-open",
    "which carers are away now, and for how long they have been away",
    handle_absence_open,
    dates="as-of",
)
