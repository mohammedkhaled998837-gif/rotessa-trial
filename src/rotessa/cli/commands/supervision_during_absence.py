"""The handler for the supervisions held while the carer was away."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import supervision_during_absence as view_render
from rotessa.domain import supervision_during_absence as absence_rules

register = common.window_table(
    "supervision-during-absence",
    "which supervisions are recorded on a day the carer was away",
    absence_rules.supervision_during_absence,
    view_render.supervision_during_absence_table,
)
