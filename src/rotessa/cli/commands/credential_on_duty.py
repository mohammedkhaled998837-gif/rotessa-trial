"""The handler for the visits on a lapsed document."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import credential_on_duty as view_render
from rotessa.domain import credential_on_duty as duty_rules

register = common.window_table(
    "credential-on-duty",
    "which visits were booked to a carer whose document had run out that day",
    duty_rules.credential_on_duty,
    view_render.credential_on_duty_table,
)
