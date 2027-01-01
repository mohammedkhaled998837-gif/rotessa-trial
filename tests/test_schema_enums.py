"""The migrated database must accept every declared value of a constrained enum."""

import re
from enum import Enum

from rotessa.specs import enums
from rotessa.store.database import Database


def test_enum_values_match_migrated_checks(database: Database) -> None:
    constraints: dict[tuple[str, str], type[Enum]] = {
        ("funders", "status"): enums.FunderStatus,
        ("clients", "status"): enums.ClientStatus,
        ("care_plans", "state"): enums.PlanState,
        ("carers", "employment_type"): enums.EmploymentType,
        ("carers", "status"): enums.CarerStatus,
        ("visits", "state"): enums.VisitState,
        ("payments", "method"): enums.PaymentMethod,
        ("medications", "route"): enums.MedRoute,
        ("medications", "status"): enums.MedStatus,
        ("medication_events", "outcome"): enums.MedOutcome,
        ("incidents", "category"): enums.IncidentCategory,
        ("incidents", "severity"): enums.IncidentSeverity,
        ("invoices", "state"): enums.InvoiceState,
    }
    for (table, column), enum in constraints.items():
        sql = database.scalar("SELECT sql FROM sqlite_master WHERE name = ?", (table,))
        check = re.search(rf"CHECK\s*\(\s*{column}\s+IN\s*\(([^)]+)\)", str(sql), re.I)
        assert check, (table, column)
        allowed = set(re.findall("'([^']+)'", check[1]))
        assert {item.value for item in enum} == allowed, (table, column)
