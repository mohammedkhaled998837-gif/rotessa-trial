"""The handler for what happened to the doses that were due."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_outcomes as view_render
from rotessa.domain import medication_outcomes as outcome_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication outcomes report."""
    parser = common.add_window(
        actions,
        "medication-outcomes",
        "what happened to the doses that were due",
        handle_medication_outcomes,
    )
    common.add_csv(parser)


def handle_medication_outcomes(ctx: CliContext, args: argparse.Namespace) -> int:
    report = outcome_rules.medication_outcomes(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "outcome": row.outcome,
                "doses": row.doses,
                "share_bp": row.share_bp(total=report.doses),
            }
            for row in report.rows
        ],
        view_render.medication_outcomes_csv(report)
        if args.csv
        else view_render.medication_outcomes_text(report),
    )
    return 0
