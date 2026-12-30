"""Migration 1: the core rota schema.

Four ideas shape it.

* **A plan is a template, a visit is a fact.** The plan says what should
  happen every week; the visit is one dated instance with its own state, carer
  and actual times. Only visits can be billed or paid, so money always traces
  back to something that was scheduled.
* **A time window is minutes from midnight**, stored as integers, because a
  rota compares windows thousands of times and a string comparison of times is
  where those bugs live.
* **Contracted hours are enforced against the visits that exist**, not against
  a counter that can drift.
* **Every status column is a CHECK constraint**, so an unknown state is
  refused by the store rather than trusted from above.
"""

from __future__ import annotations

from rotessa.store.schema_parts import PAY_LINE_COLUMNS

MIGRATION_1_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE sequences (
        name TEXT PRIMARY KEY,
        next_value INTEGER NOT NULL CHECK (next_value >= 1)
    )
    """,
    """
    CREATE TABLE funders (
        id TEXT PRIMARY KEY,
        reference TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        hourly_rate_cents INTEGER NOT NULL CHECK (hourly_rate_cents > 0),
        funded_minutes_per_week INTEGER CHECK (funded_minutes_per_week >= 0),
        payment_terms_days INTEGER NOT NULL CHECK (payment_terms_days >= 0),
        status TEXT NOT NULL CHECK (status IN ('active', 'closed')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE clients (
        id TEXT PRIMARY KEY,
        reference TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        funder_id TEXT NOT NULL REFERENCES funders(id),
        address_line1 TEXT,
        city TEXT,
        postcode TEXT,
        telephone TEXT,
        risk_flags TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL CHECK (status IN ('active', 'suspended', 'closed')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE care_plans (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        version INTEGER NOT NULL CHECK (version >= 1),
        state TEXT NOT NULL CHECK (state IN ('active', 'superseded', 'ended')),
        starts_on TEXT NOT NULL,
        ends_on TEXT,
        review_due_on TEXT,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
        UNIQUE (client_id, version)
    )
    """,
    """
    CREATE TABLE plan_visits (
        id TEXT PRIMARY KEY,
        care_plan_id TEXT NOT NULL REFERENCES care_plans(id),
        weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
        window_start_minute INTEGER NOT NULL CHECK (window_start_minute BETWEEN 0 AND 1439),
        window_end_minute INTEGER NOT NULL CHECK (window_end_minute BETWEEN 0 AND 1439),
        duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 1 AND 1440),
        required_skill TEXT,
        task TEXT NOT NULL,
        CHECK (window_start_minute < window_end_minute)
    )
    """,
    """
    CREATE TABLE carers (
        id TEXT PRIMARY KEY,
        reference TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        employment_type TEXT NOT NULL CHECK (employment_type IN ('employed', 'bank')),
        contracted_minutes_per_week INTEGER NOT NULL CHECK (contracted_minutes_per_week >= 0),
        pay_rate_cents INTEGER NOT NULL CHECK (pay_rate_cents > 0),
        status TEXT NOT NULL CHECK (status IN ('active', 'inactive')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE carer_skills (
        carer_id TEXT NOT NULL REFERENCES carers(id),
        skill TEXT NOT NULL,
        PRIMARY KEY (carer_id, skill)
    )
    """,
    """
    CREATE TABLE carer_unavailability (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        starts_on TEXT NOT NULL,
        ends_on TEXT NOT NULL,
        reason TEXT NOT NULL,
        CHECK (starts_on <= ends_on)
    )
    """,
    """
    CREATE TABLE visits (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        plan_visit_id TEXT REFERENCES plan_visits(id),
        carer_id TEXT REFERENCES carers(id),
        visit_date TEXT NOT NULL,
        window_start_minute INTEGER NOT NULL CHECK (window_start_minute BETWEEN 0 AND 1439),
        window_end_minute INTEGER NOT NULL CHECK (window_end_minute BETWEEN 0 AND 1439),
        duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 1 AND 1440),
        task TEXT NOT NULL,
        required_skill TEXT,
        state TEXT NOT NULL CHECK (
            state IN ('planned', 'assigned', 'in_progress', 'completed', 'missed', 'cancelled')
        ),
        started_at TEXT,
        completed_at TEXT,
        minutes_delivered INTEGER CHECK (minutes_delivered >= 0),
        outcome_note TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        CHECK (window_start_minute < window_end_minute)
    )
    """,
    """
    CREATE TABLE invoices (
        id TEXT PRIMARY KEY,
        number TEXT NOT NULL UNIQUE,
        funder_id TEXT NOT NULL REFERENCES funders(id),
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('draft', 'issued', 'part_paid', 'paid', 'void')),
        issued_on TEXT,
        due_on TEXT,
        minutes_billed INTEGER NOT NULL CHECK (minutes_billed >= 0),
        subtotal_cents INTEGER NOT NULL CHECK (subtotal_cents >= 0),
        tax_cents INTEGER NOT NULL CHECK (tax_cents >= 0),
        total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
        credited_cents INTEGER NOT NULL DEFAULT 0 CHECK (credited_cents >= 0),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        CHECK (period_start <= period_end)
    )
    """,
    """
    CREATE TABLE invoice_lines (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        position INTEGER NOT NULL CHECK (position >= 0),
        client_reference TEXT NOT NULL,
        description TEXT NOT NULL,
        visits INTEGER NOT NULL CHECK (visits > 0),
        minutes INTEGER NOT NULL CHECK (minutes > 0),
        rate_cents INTEGER NOT NULL CHECK (rate_cents > 0),
        amount_cents INTEGER NOT NULL,
        funded INTEGER NOT NULL CHECK (funded IN (0, 1)),
        UNIQUE (invoice_id, position)
    )
    """,
    """
    CREATE TABLE payments (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        received_on TEXT NOT NULL,
        method TEXT NOT NULL CHECK (method IN ('bank_transfer', 'card', 'cash', 'cheque')),
        reference TEXT,
        actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
        created_at TEXT NOT NULL
    )
    """,
    f"""
    CREATE TABLE pay_lines ({PAY_LINE_COLUMNS}
    )
    """,
    """
    CREATE TABLE audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
        action TEXT NOT NULL,
        entity TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        detail_json TEXT NOT NULL,
        prev_hash TEXT NOT NULL,
        hash TEXT NOT NULL UNIQUE
    )
    """,
    "CREATE INDEX idx_clients_funder ON clients (funder_id)",
    "CREATE INDEX idx_plans_client ON care_plans (client_id, state)",
    "CREATE INDEX idx_plan_visits_plan ON plan_visits (care_plan_id)",
    "CREATE INDEX idx_plan_visits_weekday ON plan_visits (weekday)",
    "CREATE INDEX idx_carer_skills_skill ON carer_skills (skill)",
    "CREATE INDEX idx_carer_unavailability_carer ON carer_unavailability (carer_id)",
    "CREATE INDEX idx_visits_client_date ON visits (client_id, visit_date)",
    "CREATE INDEX idx_visits_carer_date ON visits (carer_id, visit_date)",
    "CREATE INDEX idx_visits_state_date ON visits (state, visit_date)",
    "CREATE INDEX idx_visits_plan_visit ON visits (plan_visit_id)",
    "CREATE INDEX idx_invoices_funder ON invoices (funder_id, state)",
    "CREATE INDEX idx_invoice_lines_invoice ON invoice_lines (invoice_id)",
    "CREATE INDEX idx_payments_invoice ON payments (invoice_id)",
    "CREATE INDEX idx_pay_lines_carer ON pay_lines (carer_id)",
    "CREATE INDEX idx_audit_entity ON audit_log (entity, entity_id)",
)
