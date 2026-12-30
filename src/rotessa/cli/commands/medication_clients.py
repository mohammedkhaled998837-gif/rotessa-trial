"""The handler for how much medicine each client is on."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_clients as view_render
from rotessa.domain import medication_clients as client_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication clients report."""
    parser = common.add_window(
        actions,
        "medication-clients",
        "how much medicine each client is on",
        handle_medication_clients,
    )
    common.add_csv(parser)


def handle_medication_clients(ctx: CliContext, args: argparse.Namespace) -> int:
    report = client_rules.medication_clients(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "medicines": row.medicines,
                "doses": row.doses,
                "days": row.days,
                "doses_a_day_bp": row.doses_a_day_bp,
            }
            for row in report.clients
        ],
        view_render.medication_clients_csv(report)
        if args.csv
        else view_render.medication_clients_text(report),
    )
    return 0
