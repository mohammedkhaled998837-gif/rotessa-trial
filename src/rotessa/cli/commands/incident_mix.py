"""The handler for what kinds of incident happen."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_mix as view_render
from rotessa.domain import incident_mix as mix_rules


def handle_incident_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    mix = mix_rules.incident_mix(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "incidents": mix.incidents,
            "high": mix.high,
            "high_bp": mix.high_bp,
            "categories": [
                {
                    "category": row.category,
                    "low": row.low,
                    "medium": row.medium,
                    "high": row.high,
                    "incidents": row.incidents,
                }
                for row in mix.categories
            ],
        },
        view_render.incident_mix_csv(mix) if args.csv else view_render.incident_mix_text(mix),
    )
    return 0
