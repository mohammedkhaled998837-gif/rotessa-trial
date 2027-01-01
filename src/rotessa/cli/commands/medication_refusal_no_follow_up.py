"""The handler for the refused doses nobody followed up."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import medication_refusal_no_follow_up as view_render
from rotessa.domain import medication_refusal_no_follow_up as refusal_rules

register = common.window_table(
    "medication-refusal-no-follow-up",
    "which refused doses were never recorded as given again",
    refusal_rules.medication_refusal_no_follow_up,
    view_render.medication_refusal_no_follow_up_table,
)
