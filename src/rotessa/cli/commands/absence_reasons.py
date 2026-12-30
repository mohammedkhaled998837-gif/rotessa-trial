"""The handler for why carers are away."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_reasons as view_render
from rotessa.domain import absence_reasons as absence_rules


def handle_absence_reasons(ctx: CliContext, args: argparse.Namespace) -> int:
    report = absence_rules.absence_report(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "days": report.days,
            "absences": report.absences,
            "carers": report.carers,
            "kinds": [
                {"kind": row.kind, "absences": row.absences, "carers": row.carers, "days": row.days}
                for row in report.kinds
            ],
            "reasons": [
                {"reason": row.reason, "absences": row.absences, "days": row.days}
                for row in report.reasons
            ],
        },
        view_render.absence_reasons_csv(report)
        if args.csv
        else view_render.absence_reasons_text(report),
    )
    return 0
