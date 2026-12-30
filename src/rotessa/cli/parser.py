"""The argument tree, built in one place.

Global options come before the subcommand; every command can also be given
them, so `rotessa --json client list` and `rotessa client list --json` both
work. That tolerance is deliberate: operators type both.
"""

from __future__ import annotations

import argparse

from rotessa import __version__
from rotessa.cli.commands import register_all


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rotessa",
        description="Rota and billing operations for a home-care agency.",
        epilog="Every command accepts --json. Exit status: 0 answered, 1 negative answer, "
        "2 unusable request.",
    )
    parser.add_argument("--version", action="version", version=f"rotessa {__version__}")
    parser.add_argument("--db", metavar="PATH", help="database file (default: $ROTESSA_DB)")
    parser.add_argument("--actor", metavar="NAME", help="who is making this change")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument(
        "--log-level",
        choices=["quiet", "info", "debug"],
        default="quiet",
        help="stderr logging detail (default: quiet)",
    )
    subparsers = parser.add_subparsers(dest="group", required=True)
    register_all(subparsers)
    return parser
