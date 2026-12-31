"""Recover the delivery known at a reporting close without changing the live visit."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from rotessa.store.database import Database
from rotessa.store.records import Visit

EDITS = """WITH edits AS (
            SELECT a.id, a.entity_id AS visit_id,
                   coalesce(json_extract(a.detail_json, '$.on'), date(a.ts)) AS posted,
                   json_extract(a.detail_json, '$.before') AS prior,
                   json_extract(a.detail_json, '$.after') AS corrected
            FROM audit_log a JOIN visits v ON v.id = a.entity_id
            WHERE a.entity = 'visit' AND a.action = 'visit.correct_minutes'
              AND (json_extract(a.detail_json, '$.pay_correction') IS NOT NULL OR EXISTS (
                  SELECT 1 FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id
                  JOIN clients c ON c.reference = l.client_reference
                  JOIN audit_log w ON w.entity_id = i.id AND w.entity = 'invoice'
                  WHERE c.id = v.client_id AND v.visit_date BETWEEN i.period_start AND i.period_end
                    AND i.issued_on IS NOT NULL AND w.action = 'invoice.void' AND w.id < a.id
              ) OR EXISTS (
                  SELECT 1 FROM pay_lines p JOIN audit_log w
                    ON w.entity_id = p.period_start || '..' || p.period_end
                  WHERE p.carer_id = v.carer_id
                    AND v.visit_date BETWEEN p.period_start AND p.period_end
                    AND p.voided_at IS NOT NULL AND w.entity = 'pay_period'
                    AND w.action = 'pay.void' AND w.id < a.id
              ))
        )"""


def at_close(database: Database, records: list[Visit], end: date) -> list[Visit]:
    if not records:
        return records
    rows = database.query_all(
        EDITS
        + """
        SELECT visit_id, prior FROM edits WHERE posted > ? ORDER BY id DESC
        """,
        (end.isoformat(),),
    )
    earlier = {r["visit_id"]: r["prior"] for r in rows}
    return [replace(v, minutes_delivered=earlier[v.id]) if v.id in earlier else v for v in records]


# Report queries bind their inclusive start and end as the first two parameters.
CLOSED_VISITS = (
    EDITS
    + """, closed_visits AS (
    SELECT v.*, coalesce((SELECT prior FROM edits WHERE visit_id = v.id AND posted > ?2
                          ORDER BY id LIMIT 1), v.minutes_delivered) AS reported_minutes
    FROM visits v WHERE v.visit_date BETWEEN ?1 AND ?2
) """
)
