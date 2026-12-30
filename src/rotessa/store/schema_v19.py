"""Migration 19: the day a carer was actually paid.

A pay run is a calculation until somebody transfers the money. Before this
migration the tool could work out what a carer earned and could withdraw the
calculation, but it could not say whether the money left the account, so "what
do we still owe the carers?" had no answer and a paid run could be voided by
mistake.

Payment is recorded per line, because a run can be paid in parts and because the
line is what carries the amount. The reference is free text: a bank reference is
the agency's own convention, not the tool's.
"""

from __future__ import annotations

MIGRATION_19_STATEMENTS: tuple[str, ...] = (
    "ALTER TABLE pay_lines ADD COLUMN paid_on TEXT",
    "ALTER TABLE pay_lines ADD COLUMN paid_by TEXT",
    "ALTER TABLE pay_lines ADD COLUMN payment_reference TEXT",
    "CREATE INDEX pay_lines_by_paid ON pay_lines (paid_on)",
)
