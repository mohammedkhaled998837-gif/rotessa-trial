"""Argument helpers shared by the command modules."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import date
from typing import Literal, Protocol, TypeVar

from rotessa.cli.context import CliContext
from rotessa.cli.render.report_table import ReportTable
from rotessa.clock import parse_date
from rotessa.domain import parties as party_parties
from rotessa.domain.timeframe import parse_clock
from rotessa.errors import InputError
from rotessa.money import parse_cents, parse_rate_bp
from rotessa.specs.enums import _Labelled
from rotessa.store.database import Database


def add_actor(parser: argparse.ArgumentParser) -> None:
    # SUPPRESS, not None: a subcommand that repeats a global option must leave
    # the value alone when it is not given, or `rotessa --actor x ...` arrives at
    # the command as no actor at all.
    parser.add_argument(
        "--actor",
        metavar="NAME",
        default=argparse.SUPPRESS,
        help="who is making this change (default: $ROTESSA_ACTOR)",
    )


def add_write_flags(parser: argparse.ArgumentParser) -> None:
    """The two flags every command that changes something takes, in one call."""
    add_actor(parser)
    add_json(parser)


def add_csv(parser: argparse.ArgumentParser) -> None:
    """The flag most reports share: print the table as a file instead of a table."""
    parser.add_argument("--csv", action="store_true", help="print the table as CSV")


def add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="emit machine-readable JSON",
    )


def emit_listing(
    context: CliContext,
    payloads: list[dict[str, object]],
    text: str,
    *,
    status: int = 0,
) -> int:
    """Print a list and hand back the exit status the command promised."""
    context.emit(payloads, text)
    return status


# Keep the heading and both levels of command help on the same date basis.
_CARE_REPORTS = {
    "billing-hours",
    "billing-lag",
    "carer-margin",
    "client-billing",
    "client-billing-trend",
    "client-concentration",
    "client-hour-margin",
    "client-margin",
    "client-margin-trend",
    "client-rate-trend",
    "funder-hour-margin",
    "funder-margin",
    "funder-margin-trend",
    "funder-rate-trend",
    "margin",
    "margin-per-hour",
    "pay-per-delivered-hour",
    "rate-ageing",
    "rate-drift",
    "rate-gap",
    "task-margin",
    "unbilled-care",
    "unfunded",
    "unfunded-cost",
    "unfunded-share",
    "unit-cost",
    "visit-value",
}


def add_window(
    actions: argparse._SubParsersAction[argparse.ArgumentParser],
    name: str,
    help_text: str,
    handler: Callable[..., int],
) -> argparse.ArgumentParser:
    """A command that reads a date window: --from, --to and --json.

    Every report and every rota sweep takes the same two dates, so they are
    declared in one place and the commands differ only in what they do.
    """
    if name in _CARE_REPORTS:
        help_text = help_text.removesuffix(", month by month") + " by month of care"
        parser = actions.add_parser(name, help=help_text, description=help_text)
        parser.set_defaults(
            report_heading=name.replace("-", " ").capitalize() + " by month of care"
        )
    else:
        parser = actions.add_parser(name, help=help_text)
    parser.add_argument("--from", dest="start", required=True, type=iso_date)
    parser.add_argument("--to", dest="end", required=True, type=iso_date)
    add_json(parser)
    parser.set_defaults(handler=handler)
    return parser


def cents(text: str) -> int:
    """An argparse type for a money amount given as a decimal string."""
    try:
        return parse_cents(text)
    except InputError as exc:
        raise argparse.ArgumentTypeError(exc.message) from exc


def iso_date(text: str) -> object:
    try:
        return parse_date(text)
    except InputError as exc:
        raise argparse.ArgumentTypeError(exc.message) from exc


def clock_time(text: str) -> int:
    try:
        return parse_clock(text)
    except InputError as exc:
        raise argparse.ArgumentTypeError(exc.message) from exc


def client_or_refuse(database: Database, reference: str) -> str:
    """The client id behind a reference or a name, or a refusal naming the command to run.

    The desk types what it knows: the code off the invoice, or the name off the plan. A name that
    matches more than one client is refused with the codes, because guessing which one somebody
    meant is how a note lands on the wrong record.
    """
    return party_parties.require_client(database, reference).id


def enum_type(enum_class: type[_Labelled], field: str) -> Callable[[str], _Labelled]:
    """An argparse type that accepts any member of an enum, by value."""

    def parse(text: str) -> _Labelled:
        try:
            return enum_class.parse(text, field=field)
        except InputError as exc:
            raise argparse.ArgumentTypeError(exc.message) from exc

    return parse


def weekday(text: str) -> int:
    """Accept a weekday as a name or as 0-6 with Monday first."""
    names = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
    cleaned = text.strip().lower()[:3]
    if cleaned in names:
        return names.index(cleaned)
    if text.strip().isdigit() and 0 <= int(text) <= 6:
        return int(text)
    raise argparse.ArgumentTypeError(
        "weekday must be a day name (mon..sun) or 0-6 with Monday as 0"
    )


def rate_bp(text: str) -> int:
    """An argparse type for an annual percentage written as a person writes it."""
    try:
        return parse_rate_bp(text, field="rate")
    except InputError as exc:
        raise argparse.ArgumentTypeError(exc.message) from exc


def report(
    name: str,
    help_text: str,
    handler: Callable[[CliContext, argparse.Namespace], int],
    *,
    dates: Literal["window", "as-of"] | None = None,
) -> Callable[[argparse._SubParsersAction[argparse.ArgumentParser]], None]:
    """Register a table with the standard output options and its date arguments."""

    def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
        if dates == "window":
            parser = add_window(actions, name, help_text, handler)
        else:
            parser = actions.add_parser(name, help=help_text)
            if dates == "as-of":
                parser.add_argument("--as-of", type=iso_date)
            add_json(parser)
            parser.set_defaults(handler=handler)
        add_csv(parser)

    return register


def emit_table(ctx: CliContext, args: argparse.Namespace, table: ReportTable) -> None:
    """Only build the selected output, retaining JSON priority over CSV."""
    if ctx.json_mode:
        ctx.emit(table.payload(), "")
    else:
        ctx.emit(None, table.csv() if args.csv else table.text())


_Report = TypeVar("_Report", covariant=True)


class WindowReader(Protocol[_Report]):
    """A report that needs only the database and two dates."""

    def __call__(self, database: Database, /, *, start: date, end: date) -> _Report: ...


def window_table(
    name: str,
    help_text: str,
    read: WindowReader[_Report],
    render: Callable[[_Report], ReportTable],
) -> Callable[[argparse._SubParsersAction[argparse.ArgumentParser]], None]:
    """Connect a window query to its table for reports with no extra options or status rules."""

    def handle(ctx: CliContext, args: argparse.Namespace) -> int:
        result = read(ctx.database, start=args.start, end=args.end)
        emit_table(ctx, args, render(result))
        return 0

    return report(name, help_text, handle, dates="window")
