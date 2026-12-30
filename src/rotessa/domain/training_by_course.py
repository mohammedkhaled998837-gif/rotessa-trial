"""How many carers hold each mandatory course, and how many have let it lapse.

The training report lists the gaps one carer at a time, which is what a supervisor rings
about. An inspection asks the other way round: for each course, how many carers are
current, how many are inside the last month of a certificate, and how many cannot deliver
until they have redone it. A course nobody is current on is a service that cannot be
delivered, however good the rota looks.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import training as training_service
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CourseCoverage:
    """One course: the carers current on it, and the ones who are not."""

    course: str
    current: int
    expiring: int
    expired: int
    missing: int

    @property
    def carers(self) -> int:
        return self.current + self.expiring + self.expired + self.missing

    @property
    def covered_bp(self) -> int:
        """The carers with a certificate that has not lapsed, in basis points."""
        if self.carers == 0:
            return 0
        return ((self.current + self.expiring) * 10_000) // self.carers

    @property
    def lapsed(self) -> int:
        """The carers an inspection would mark: lapsed or never done."""
        return self.expired + self.missing


def training_by_course(database: Database, *, as_of: date) -> list[CourseCoverage]:
    """Every mandatory course, the one fewest carers hold first.

    The matrix is read rather than the training rows, so a course a carer has never done
    is counted against them: a missing certificate and a lapsed one are both a carer who
    cannot deliver that care today.
    """
    counts: dict[str, list[int]] = {}
    for cell in training_service.matrix(database, as_of=as_of):
        entry = counts.setdefault(str(cell.course), [0, 0, 0, 0])
        if cell.state == "current":
            entry[0] += 1
        elif cell.state == "expiring":
            entry[1] += 1
        elif cell.state == "expired":
            entry[2] += 1
        else:
            entry[3] += 1
    rows = [
        CourseCoverage(
            course=course,
            current=amounts[0],
            expiring=amounts[1],
            expired=amounts[2],
            missing=amounts[3],
        )
        for course, amounts in counts.items()
    ]
    return sorted(rows, key=lambda row: (row.covered_bp, row.course))
