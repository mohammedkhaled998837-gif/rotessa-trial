"""Keep the withdrawal date separate from the invoice and service dates.

The audit log stores UTC instants. Only the matching invoice event supplies
a historical date. A missing or unreadable event leaves the date unknown.
"""

MIGRATION_35_STATEMENTS = (
    "ALTER TABLE invoices ADD COLUMN voided_on TEXT",
    """
    UPDATE invoices
       SET voided_on = (
           SELECT date(a.ts) FROM audit_log a
           WHERE a.entity = 'invoice' AND a.entity_id = invoices.id
             AND a.action = 'invoice.void' AND date(a.ts) IS NOT NULL
           ORDER BY a.id LIMIT 1
       )
     WHERE state = 'void'
    """,
)
