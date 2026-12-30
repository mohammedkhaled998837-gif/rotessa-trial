"""Operational counters, in a shape a monitoring system can scrape.

A CLI has no HTTP endpoint to hang `/metrics` on, so the counters are printed
in the Prometheus text exposition format instead. A cron job or a sidecar can
scrape `rotessa diag metrics --format prometheus` and the numbers land in the
same dashboards as everything else, which is what an agency's operations team
actually needs to alert on: uncovered visits climbing, missed visits appearing,
receivables ageing.

Every counter is computed from the database in one statement, so a scrape never
holds a transaction open and never reports a half-written number.
"""

from __future__ import annotations

from collections.abc import Mapping

from rotessa.store import billing as billing_store
from rotessa.store.database import Database

METRIC_HELP: Mapping[str, tuple[str, str]] = {
    "rotessa_funders": ("gauge", "Registered funder contracts."),
    "rotessa_clients": ("gauge", "Registered clients."),
    "rotessa_clients_suspended": ("gauge", "Clients whose care is suspended."),
    "rotessa_carers_active": ("gauge", "Carers currently active."),
    "rotessa_visits_scheduled": ("gauge", "Visits still to be delivered."),
    "rotessa_visits_uncovered": ("gauge", "Scheduled visits with no carer assigned."),
    "rotessa_visits_missed": ("gauge", "Visits recorded as missed."),
    "rotessa_invoices_unpaid": ("gauge", "Issued invoices not yet settled."),
    "rotessa_outstanding_cents": ("gauge", "Money owed on issued invoices, in cents."),
    "rotessa_audit_entries": ("counter", "Audit entries written."),
}


def counters(database: Database) -> dict[str, int]:
    """Every operational counter, in one pass over the database."""
    return {
        "rotessa_funders": database.scalar_int("SELECT count(*) FROM funders"),
        "rotessa_clients": database.scalar_int("SELECT count(*) FROM clients"),
        "rotessa_clients_suspended": database.scalar_int(
            "SELECT count(*) FROM clients WHERE status = 'suspended'"
        ),
        "rotessa_carers_active": database.scalar_int(
            "SELECT count(*) FROM carers WHERE status = 'active'"
        ),
        "rotessa_visits_scheduled": database.scalar_int(
            "SELECT count(*) FROM visits WHERE state IN ('planned', 'assigned', 'in_progress')"
        ),
        "rotessa_visits_uncovered": database.scalar_int(
            "SELECT count(*) FROM visits WHERE state = 'planned' AND carer_id IS NULL"
        ),
        "rotessa_visits_missed": database.scalar_int(
            "SELECT count(*) FROM visits WHERE state = 'missed'"
        ),
        "rotessa_invoices_unpaid": database.scalar_int(
            "SELECT count(*) FROM invoices WHERE state IN ('issued', 'part_paid')"
        ),
        "rotessa_outstanding_cents": billing_store.total_outstanding(database),
        "rotessa_audit_entries": database.scalar_int("SELECT count(*) FROM audit_log"),
    }


def render_prometheus(values: Mapping[str, int]) -> str:
    """The counters as Prometheus text exposition format."""
    lines: list[str] = []
    for name, value in values.items():
        kind, help_text = METRIC_HELP.get(name, ("gauge", "Rotessa counter."))
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {kind}")
        lines.append(f"{name} {value}")
    return "\n".join(lines)
