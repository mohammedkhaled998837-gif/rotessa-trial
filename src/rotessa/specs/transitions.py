"""The visit and invoice state machines, and the one guard that enforces them."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import TypeVar

from rotessa.errors import TransitionError
from rotessa.specs.enums import InvoiceState, VisitState

VISIT_MOVES: Mapping[VisitState, frozenset[VisitState]] = MappingProxyType(
    {
        VisitState.PLANNED: frozenset({VisitState.ASSIGNED, VisitState.CANCELLED}),
        VisitState.ASSIGNED: frozenset(
            {VisitState.IN_PROGRESS, VisitState.PLANNED, VisitState.MISSED, VisitState.CANCELLED}
        ),
        VisitState.IN_PROGRESS: frozenset({VisitState.COMPLETED, VisitState.MISSED}),
        VisitState.COMPLETED: frozenset(),
        VisitState.MISSED: frozenset(),
        VisitState.CANCELLED: frozenset(),
    }
)

INVOICE_MOVES: Mapping[InvoiceState, frozenset[InvoiceState]] = MappingProxyType(
    {
        InvoiceState.DRAFT: frozenset({InvoiceState.ISSUED, InvoiceState.VOID}),
        InvoiceState.ISSUED: frozenset(
            {
                InvoiceState.PART_PAID,
                InvoiceState.PAID,
                InvoiceState.WRITTEN_OFF,
                InvoiceState.VOID,
            }
        ),
        InvoiceState.PART_PAID: frozenset(
            {InvoiceState.PAID, InvoiceState.WRITTEN_OFF, InvoiceState.VOID}
        ),
        InvoiceState.PAID: frozenset({InvoiceState.VOID}),
        InvoiceState.WRITTEN_OFF: frozenset(),
        InvoiceState.VOID: frozenset(),
    }
)

#: Visit states that a funder is billed for.
BILLABLE_STATES: frozenset[VisitState] = frozenset({VisitState.COMPLETED})

#: Visit states that a carer is paid for.
PAYABLE_STATES: frozenset[VisitState] = frozenset({VisitState.COMPLETED})

#: Visit states that still occupy a carer's diary.
OCCUPYING_STATES: frozenset[VisitState] = frozenset(
    {VisitState.PLANNED, VisitState.ASSIGNED, VisitState.IN_PROGRESS}
)

_StateT = TypeVar("_StateT", VisitState, InvoiceState)


def require_transition(
    current: _StateT,
    target: _StateT,
    moves: Mapping[_StateT, frozenset[_StateT]],
    *,
    entity: str,
) -> None:
    """Refuse a move the state machine does not allow."""
    if current == target:
        raise TransitionError(
            f"{entity} is already {current}",
            context={"entity": entity, "state": str(current)},
        )
    allowed = moves.get(current, frozenset())
    if target not in allowed:
        options = ", ".join(sorted(str(state) for state in allowed)) or "nothing"
        raise TransitionError(
            f"{entity} cannot move from {current} to {target}",
            hint=f"from {current} the allowed moves are: {options}",
            context={"entity": entity, "from": str(current), "to": str(target)},
        )
