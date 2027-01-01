"""The handler for the carers past an appraisal."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import appraisal_lapsed as view_render
from rotessa.domain import appraisal_lapsed as appraisal_rules


def handle_appraisal_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = appraisal_rules.appraisal_lapsed(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "last_held_on": (
                    None if row.last_held_on is None else row.last_held_on.isoformat()
                ),
                "next_due_on": (None if row.next_due_on is None else row.next_due_on.isoformat()),
                "days_over": None if row.never else row.days_over,
            }
            for row in report.rows
        ],
        view_render.appraisal_lapsed_csv(report)
        if args.csv
        else view_render.appraisal_lapsed_text(report),
    )
    return 0


register = common.report(
    "appraisal-lapsed",
    "which carers are past an appraisal, or never had one",
    handle_appraisal_lapsed,
    dates="as-of",
)
