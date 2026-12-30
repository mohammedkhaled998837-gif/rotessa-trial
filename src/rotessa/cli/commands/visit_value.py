"""The handler for what a visit is worth against its cost."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_value as view_render
from rotessa.domain import visit_value as value_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit value report."""
    parser = common.add_window(
        actions, "visit-value", "what a visit is worth against what it costs", handle_visit_value
    )
    common.add_csv(parser)


def handle_visit_value(ctx: CliContext, args: argparse.Namespace) -> int:
    report = value_rules.visit_value(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "band": band.band,
                "visits": band.visits,
                "minutes": band.minutes,
                "billed_cents": band.billed_cents,
                "pay_cents": band.pay_cents,
                "margin_cents": band.margin_cents,
                "margin_per_hour_cents": band.margin_per_hour_cents,
            }
            for band in report.bands
        ],
        view_render.visit_value_csv(report) if args.csv else view_render.visit_value_text(report),
    )
    return 0
