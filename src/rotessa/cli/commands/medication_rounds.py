"""The handler for the size of the medicine rounds."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_rounds as view_render
from rotessa.domain import medication_rounds as round_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medicine rounds report."""
    parser = common.add_window(
        actions, "medication-rounds", "how big the medicine rounds are", handle_medication_rounds
    )
    common.add_csv(parser)


def handle_medication_rounds(ctx: CliContext, args: argparse.Namespace) -> int:
    report = round_rules.medication_rounds(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "band": band.band,
                "doses": band.doses,
                "clients": band.clients,
                "days": band.days,
                "doses_a_day_bp": band.doses_a_day_bp,
            }
            for band in report.bands
        ],
        view_render.medication_rounds_csv(report)
        if args.csv
        else view_render.medication_rounds_text(report),
    )
    return 0
