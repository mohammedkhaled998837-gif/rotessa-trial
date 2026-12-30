"""The handler for who has been away."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_by_carer as view_render
from rotessa.domain import absence_by_carer as absence_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the per-carer absence report."""
    parser = common.add_window(
        actions,
        "absence-by-carer",
        "who has been away, how often and for how long",
        handle_absence_by_carer,
    )
    common.add_csv(parser)


def handle_absence_by_carer(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = absence_rules.absence_by_carer(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "spells": row.spells,
                "days": row.days,
                "average_spell_days": row.average_spell_days,
            }
            for row in rows
        ],
        view_render.absence_by_carer_csv(rows)
        if args.csv
        else view_render.absence_by_carer_text(rows),
    )
    return 0
