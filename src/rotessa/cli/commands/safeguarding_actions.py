"""The handler for the promised safeguarding actions report."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import safeguarding_actions as view_render
from rotessa.domain import safeguarding_actions as action_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the safeguarding actions report."""
    parser = common.add_window(
        actions,
        "safeguarding-actions",
        "what the agency promised after an incident, month by month, done on time or not",
        handle_safeguarding_actions,
    )
    common.add_csv(parser)


def handle_safeguarding_actions(ctx: CliContext, args: argparse.Namespace) -> int:
    report = action_rules.safeguarding_actions(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "incidents": month.incidents,
                "actions": month.actions,
                "done": month.done,
                "late": month.late,
                "outstanding": month.outstanding,
                "on_time_share": month.on_time_share,
            }
            for month in report.months
        ],
        view_render.safeguarding_actions_csv(report)
        if args.csv
        else view_render.safeguarding_actions_text(report),
    )
    return 0
