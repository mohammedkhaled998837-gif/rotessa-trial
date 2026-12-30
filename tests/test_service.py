"""The HTTP surface: honest health, readiness, and metrics that never write."""

from __future__ import annotations

import json
import threading
from http.client import HTTPConnection
from http.server import HTTPServer

from rotessa.service import health
from rotessa.service import http as service
from rotessa.store.database import Database


def test_a_healthy_database_says_so(database: Database) -> None:
    report = health.check(database)
    assert report.ready is True
    assert report.ok is True
    assert report.integrity == "ok"
    assert report.payload()["audit"]["intact"] is True


def test_healthz_answers_with_json(database: Database) -> None:
    status, content_type, body = service.respond(database, "/healthz")
    assert status == 200
    assert content_type == service.JSON_TYPE
    assert json.loads(body)["ok"] is True


def test_readyz_answers_only_readiness(database: Database) -> None:
    status, _, body = service.respond(database, "/readyz")
    assert status == 200
    assert json.loads(body) == {"ready": True}


def test_metrics_are_prometheus_text(database: Database) -> None:
    status, content_type, body = service.respond(database, "/metrics")
    assert status == 200
    assert content_type == service.PROMETHEUS_TYPE
    assert "rotessa_clients" in body


def test_an_unknown_endpoint_is_a_404(database: Database) -> None:
    status, _, body = service.respond(database, "/nope")
    assert status == 404
    assert json.loads(body)["error"] == "no such endpoint"


def test_a_query_string_is_ignored(database: Database) -> None:
    assert service.respond(database, "/healthz?probe=1")[0] == 200


def test_a_broken_audit_chain_makes_the_deployment_unhealthy(database: Database) -> None:
    from rotessa.store import audit

    with database.transaction():
        audit.record(
            database,
            ts="2026-03-02T09:00:00Z",
            actor="tester",
            action="client.create",
            entity="client",
            entity_id="cli_1",
            detail={"reference": "CLI-0001"},
        )
    database.execute('UPDATE audit_log SET detail_json = \'{"reference":"CLI-9999"}\' WHERE id = 1')
    status, _, body = service.respond(database, "/healthz")
    assert status == 503
    assert json.loads(body)["ok"] is False


def test_the_server_answers_a_real_request(database: Database) -> None:
    """The database stays on this thread; only the client runs in another."""
    server = HTTPServer(("127.0.0.1", 0), service.make_handler(database))
    host, port = server.server_address[:2]
    seen: list[tuple[int, bytes]] = []

    def ask() -> None:
        connection = HTTPConnection(str(host), int(port), timeout=5)
        connection.request("GET", "/readyz")
        response = connection.getresponse()
        seen.append((response.status, response.read()))
        connection.close()

    client = threading.Thread(target=ask, daemon=True)
    client.start()
    server.handle_request()
    client.join(timeout=5)
    server.server_close()
    assert seen[0][0] == 200
    assert json.loads(seen[0][1])["ready"] is True
