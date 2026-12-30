"""Serving notice on a contract, and what the contract owes before it ends.

The terms carry the notice period. Serving it is the act that starts the clock: the contract
ends the number of days the terms in force that day owe, counted from the day notice was served.
The end day is written down with the notice, so renegotiating the period afterwards cannot move
a contract that is already ending.

Notice is served once. Serving it again while one is running would leave two end days on the
same contract, and the desk would not know which one it is working to.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.clock import Clock
from rotessa.domain import parties
from rotessa.errors import InputError
from rotessa.store import notices as notice_store
from rotessa.store import parties as party_store
from rotessa.store import terms as term_store
from rotessa.store.database import Database
from rotessa.store.notices import FunderNotice


def serve_notice(
    database: Database,
    clock: Clock,
    *,
    funder_reference: str,
    served_on: date,
    note: str,
    actor: str,
) -> FunderNotice:
    """Record that notice was served, and the day the contract therefore ends."""
    funder = parties.require_funder(database, funder_reference)
    terms = term_store.terms_on(database, funder.id, served_on)
    if terms is None:
        raise InputError(
            "this funder has no terms agreed for that day, so there is no notice to serve",
            context={"funder": funder.reference, "day": served_on.isoformat()},
        )
    running = notice_store.latest(database, funder.id)
    if running is not None and running.ends_on >= served_on:
        raise InputError(
            "this contract is already ending on a later day",
            context={"funder": funder.reference, "ends": running.ends_on.isoformat()},
        )
    notice = FunderNotice(
        id=f"ntc_{funder.id}_{served_on.isoformat()}",
        funder_id=funder.id,
        served_on=served_on,
        notice_days=terms.notice_days,
        ends_on=served_on + timedelta(days=terms.notice_days),
        note=note,
        created_at=clock.now(),
        created_by=actor,
    )
    notice_store.insert(database, notice)
    return notice


@dataclass(frozen=True, slots=True)
class EndingContract:
    """One contract ending, and what is still booked after the day it ends."""

    funder_reference: str
    funder_name: str
    served_on: date
    notice_days: int
    ends_on: date
    clients: int
    visits_after: int


def ending_contracts(database: Database, *, start: date, end: date) -> tuple[EndingContract, ...]:
    """Every contract whose notice period ends in a window.

    ``visits_after`` is the part worth acting on: care booked for a day the contract will no
    longer cover, which the rota will keep delivering unless somebody moves it.
    """
    rows = []
    for row in notice_store.ending_between(database, start=start, end=end):
        funder = parties.require_funder(database, str(row["funder"]))
        rows.append(
            EndingContract(
                funder_reference=funder.reference,
                funder_name=funder.name,
                served_on=date.fromisoformat(str(row["served_on"])),
                notice_days=int(row["notice_days"]),
                ends_on=date.fromisoformat(str(row["ends_on"])),
                clients=len(party_store.list_clients(database, funder_id=funder.id)),
                visits_after=notice_store.visits_booked_after(
                    database,
                    funder_id=funder.id,
                    after=date.fromisoformat(str(row["ends_on"])),
                ),
            )
        )
    return tuple(rows)


def withdraw_notice(
    database: Database,
    *,
    funder_reference: str,
    withdrawn_on: date,
    actor: str,
) -> FunderNotice:
    """Withdraw the notice still standing on a contract.

    The row stays and the day it was withdrawn is written on it, so the contract stops counting
    as ending everywhere at once: the rota stops skipping days, the invoice guard stops refusing
    periods, and the report stops listing it. Withdrawing nothing is refused rather than ignored,
    because a command that silently does nothing is how a desk ends up believing it is covered.
    """
    funder = parties.require_funder(database, funder_reference)
    running = notice_store.latest(database, funder.id)
    if running is None:
        raise InputError(
            "this contract has no notice to withdraw",
            context={"funder": funder.reference},
        )
    if withdrawn_on < running.served_on:
        raise InputError(
            "a notice cannot be withdrawn before it was served",
            context={
                "served": running.served_on.isoformat(),
                "withdrawn": withdrawn_on.isoformat(),
            },
        )
    notice_store.withdraw(database, notice_id=running.id, on=withdrawn_on, actor=actor)
    return notice_store.latest(database, funder.id) or FunderNotice(
        id=running.id,
        funder_id=running.funder_id,
        served_on=running.served_on,
        notice_days=running.notice_days,
        ends_on=running.ends_on,
        note=running.note,
        created_at=running.created_at,
        created_by=running.created_by,
        withdrawn_on=withdrawn_on,
        withdrawn_by=actor,
    )
