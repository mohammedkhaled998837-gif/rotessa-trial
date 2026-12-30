"""A tiny HTTP surface: liveness, readiness and metrics.

One thread serves one request at a time, on purpose. The database connection is
opened once and shared, and SQLite connections are not safe to hand to several
threads; a monitoring endpoint does not need concurrency, it needs to be right.

Nothing here writes. A scrape or a probe that changed the database would be a
way to make a failing system look busy.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from rotessa import metrics
from rotessa.service.health import check
from rotessa.store.database import Database

JSON_TYPE = "application/json"
PROMETHEUS_TYPE = "text/plain; version=0.0.4; charset=utf-8"

Response = tuple[int, str, str]


def respond(database: Database, path: str) -> Response:
    """Answer one request: status, content type and body."""
    route = path.split("?", 1)[0].rstrip("/") or "/"
    if route == "/healthz":
        health = check(database)
        body = json.dumps(health.payload(), sort_keys=True)
        return (HTTPStatus.OK if health.ok else HTTPStatus.SERVICE_UNAVAILABLE, JSON_TYPE, body)
    if route == "/readyz":
        health = check(database)
        body = json.dumps({"ready": health.ready}, sort_keys=True)
        return (HTTPStatus.OK if health.ready else HTTPStatus.SERVICE_UNAVAILABLE, JSON_TYPE, body)
    if route == "/metrics":
        return (
            HTTPStatus.OK,
            PROMETHEUS_TYPE,
            metrics.render_prometheus(metrics.counters(database)),
        )
    return (HTTPStatus.NOT_FOUND, JSON_TYPE, json.dumps({"error": "no such endpoint"}))


def make_handler(database: Database) -> type[BaseHTTPRequestHandler]:
    """A request handler bound to one open database."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            status, content_type, body = respond(database, self.path)
            encoded = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            """Keep the standard library's stderr noise out of the logs."""

    return Handler


def serve(database: Database, *, host: str, port: int) -> None:
    """Serve until interrupted."""
    server = HTTPServer((host, port), make_handler(database))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
