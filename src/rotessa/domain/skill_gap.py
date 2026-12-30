"""The skills the plans ask for against the carers who can deliver them.

An uncovered-visit report says nobody is on a visit today; by the time that is true the
rota has already failed. The gap is upstream of it: which skills the active plans require,
and how many active carers hold each one. A skill nobody holds is a plan the agency has
promised and cannot deliver, and it is worth knowing before the visit is generated.

Only active carers count. A skill held by a carer who has left is not capacity, and a
skill held by one carer is capacity only until that carer is on leave.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.store import carers as carer_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SkillGap:
    """One required skill, the plan lines asking for it, and the carers who hold it."""

    skill: str
    plan_lines: int
    carers: int

    @property
    def covered(self) -> bool:
        """Whether anybody on the rota can deliver it at all."""
        return self.carers > 0

    @property
    def lines_per_carer(self) -> int:
        """How much of the week's plan each carer holding it would carry, rounded up."""
        if self.carers == 0:
            return self.plan_lines
        return -(-self.plan_lines // self.carers)


@dataclass(frozen=True, slots=True)
class SkillReport:
    """Every skill the active plans require, the ones nobody holds first."""

    skills: tuple[SkillGap, ...]

    @property
    def uncovered(self) -> tuple[SkillGap, ...]:
        """The skills an active plan asks for that no active carer holds."""
        return tuple(skill for skill in self.skills if not skill.covered)


def skill_gap(database: Database) -> SkillReport:
    """The required skills, sorted so the skills nobody can deliver come first."""
    held = carer_store.skill_counts(database)
    required = plan_store.required_skills(database)
    skills = tuple(
        sorted(
            (
                SkillGap(skill=skill, plan_lines=lines, carers=held.get(skill, 0))
                for skill, lines in required
            ),
            key=lambda gap: (gap.carers, -gap.plan_lines, gap.skill),
        )
    )
    return SkillReport(skills=skills)
