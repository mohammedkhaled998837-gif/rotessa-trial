"""The handler for which clients refuse their medicine."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_refusals as view_render
from rotessa.domain import medication_refusals as refusal_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication refusals report."""
    parser = common.add_window(
        actions,
        "medication-refusals",
        "which clients refuse their medicine, and how often",
        handle_medication_refusals,
    )
    common.add_csv(parser)


def handle_medication_refusals(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refusal_rules.medication_refusals(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "doses": row.doses,
                "refused": row.refused,
                "withheld": row.withheld,
                "refused_bp": row.refused_bp,
            }
            for row in report.rows
        ],
        view_render.medication_refusals_csv(report)
        if args.csv
        else view_render.medication_refusals_text(report),
    )
    return 0
