"""The handler for carer documents that lapsed before they were issued."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import credential_expires_before_issue as view_render
from rotessa.domain import credential_expires_before_issue as lapse_rules

register = common.window_table(
    "credential-expires-before-issue",
    "which carer documents run out before they were issued",
    lapse_rules.credential_expires_before_issue,
    view_render.credential_expires_before_issue_table,
)
