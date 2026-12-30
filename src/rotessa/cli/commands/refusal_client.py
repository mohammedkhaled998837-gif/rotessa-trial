"""The handler for the clients who refused their medicine."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refusal_client as view_render
from rotessa.domain import refusal_client as refusal_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refusal by client report."""
    parser = common.add_window(
        actions,
        "refusal-client",
        "which clients refused their medicine, and what share of their doses that was",
        handle_refusal_client,
    )
    common.add_csv(parser)


def handle_refusal_client(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refusal_rules.refusal_client(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "refused": row.refused,
                "doses": row.doses,
                "share": None if row.share is None else round(row.share, 3),
            }
            for row in report.rows
        ],
        view_render.refusal_client_csv(report)
        if args.csv
        else view_render.refusal_client_text(report),
    )
    return 0
