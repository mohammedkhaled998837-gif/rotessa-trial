"""The handler for the doses nobody recorded."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_missing as view_render
from rotessa.domain import medication_missing as missing_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication missing report."""
    parser = common.add_window(
        actions,
        "medication-missing",
        "which clients had doses due that nobody recorded",
        handle_medication_missing,
    )
    common.add_csv(parser)


def handle_medication_missing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = missing_rules.medication_missing(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "expected": row.expected,
                "recorded": row.recorded,
                "missing": row.missing,
                "share": None if row.share is None else round(row.share, 3),
            }
            for row in report.rows
        ],
        view_render.medication_missing_csv(report)
        if args.csv
        else view_render.medication_missing_text(report),
    )
    return 0
