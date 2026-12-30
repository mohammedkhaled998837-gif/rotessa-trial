"""One module per area of the tool, each registering its own commands."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence

from rotessa.cli.commands import (
    absence,
    complaints,
    core,
    credentials,
    incidents,
    medication,
    money,
    payroll,
    reporting,
    returns,
    risks,
    rota,
    supervision,
    system,
    training,
)

REGISTRARS: Sequence[Callable[[argparse._SubParsersAction[argparse.ArgumentParser]], None]] = (
    absence.register,
    complaints.register,
    core.register,
    rota.register,
    medication.register,
    credentials.register,
    incidents.register,
    money.register,
    payroll.register,
    reporting.register,
    returns.register,
    risks.register,
    supervision.register,
    training.register,
    system.register,
)


def register_all(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    for registrar in REGISTRARS:
        registrar(subparsers)
