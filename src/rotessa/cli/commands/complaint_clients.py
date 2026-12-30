"""The handler for which clients the complaints are about."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_clients as view_render
from rotessa.domain import complaint_clients as client_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint clients report."""
    parser = common.add_window(
        actions,
        "complaint-clients",
        "which clients the complaints are about",
        handle_complaint_clients,
    )
    common.add_csv(parser)


def handle_complaint_clients(ctx: CliContext, args: argparse.Namespace) -> int:
    report = client_rules.complaint_clients(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "complaints": row.complaints,
                "upheld": row.upheld,
            }
            for row in report.rows
        ],
        view_render.complaint_clients_csv(report)
        if args.csv
        else view_render.complaint_clients_text(report),
    )
    return 0
