"""Migration 34: withdrawing a notice.

Notice served in error happens: the wrong contract, a date agreed and then unagreed, a funder who
came back before the period ran. The record of the notice stays, because it was served and the
journal says so, and a withdrawal is written beside it rather than deleting it. A withdrawn
notice stops counting everywhere the notice counted: the end day, the rota stop, the invoice
guard.
"""

from __future__ import annotations

MIGRATION_34_STATEMENTS: tuple[str, ...] = (
    "ALTER TABLE funder_notices ADD COLUMN withdrawn_on TEXT",
    "ALTER TABLE funder_notices ADD COLUMN withdrawn_by TEXT",
)
