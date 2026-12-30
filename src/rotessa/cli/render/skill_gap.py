"""The skills the plans ask for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.skill_gap import SkillReport


def skill_gap_text(report: SkillReport) -> str:
    """Each required skill, the plan lines asking for it, and the carers who hold it."""
    body = listing(
        report.skills,
        "No active plan asks for a skill.",
        ["Skill", "Plan lines", "Carers", "Lines per carer"],
        lambda gap: [
            gap.skill,
            str(gap.plan_lines),
            str(gap.carers),
            str(gap.lines_per_carer),
        ],
    )
    return f"{body}\n  {len(report.uncovered)} skill(s) no active carer holds"


def skill_gap_csv(report: SkillReport) -> str:
    """The same rows as a file, one skill each."""
    return csv_text(
        ["skill", "plan_lines", "carers", "lines_per_carer"],
        [
            [gap.skill, str(gap.plan_lines), str(gap.carers), str(gap.lines_per_carer)]
            for gap in report.skills
        ],
    )
