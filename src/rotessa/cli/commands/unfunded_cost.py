"""The handler for the care beyond each cap, priced."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import unfunded_cost as view_render
from rotessa.domain import unfunded_cost as cost_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unfunded cost report."""
    parser = common.add_window(
        actions, "unfunded-cost", "what the care beyond each cap was worth", handle_unfunded_cost
    )
    common.add_csv(parser)


def handle_unfunded_cost(ctx: CliContext, args: argparse.Namespace) -> int:
    report = cost_rules.unfunded_cost(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "funder": row.funder_reference,
                "invoices": row.invoices,
                "minutes": row.minutes,
                "value_cents": row.value_cents,
            }
            for row in report.clients
        ],
        view_render.unfunded_cost_csv(report)
        if args.csv
        else view_render.unfunded_cost_text(report),
    )
    return 0
