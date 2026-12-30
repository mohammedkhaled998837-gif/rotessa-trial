"""Migration 13: the reminders sent about an unpaid invoice.

An agency chases money by sending a reminder and then another. The audit trail
records that a command ran, which is not the same as recording what was sent to
whom, so a reminder is its own row: it can be counted, and the ageing report can
say when the last one went out.

One reminder per invoice per day is a unique index rather than a rule in the
service, because two coordinators chasing the same invoice in the same morning
is exactly the case a service-level check races on.
"""

from __future__ import annotations

MIGRATION_13_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE invoice_reminders (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        sent_on TEXT NOT NULL,
        channel TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (invoice_id, sent_on)
    )
    """,
    "CREATE INDEX invoice_reminders_by_invoice ON invoice_reminders (invoice_id, sent_on)",
)
