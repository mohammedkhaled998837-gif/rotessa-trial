"""Housekeeping: the database, settings, the audit trail and diagnostics."""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
from pathlib import Path

from rotessa import __version__
from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.clock import format_instant
from rotessa.errors import InputError, StorageError
from rotessa.metrics import counters, render_prometheus
from rotessa.service import http as service
from rotessa.store import pricing
from rotessa.store.audit import recent, verify_chain
from rotessa.store.billing_reports import undated_withdrawals
from rotessa.store.database import Database
from rotessa.store.integrity import check_references
from rotessa.store.migrations import MIGRATIONS, apply_migrations, schema_version
from rotessa.store.settings import DEFAULT_SETTINGS, all_settings, set_setting


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    db = subparsers.add_parser("db", help="database maintenance")
    actions = db.add_subparsers(dest="command", required=True)
    init = actions.add_parser("init", help="create the database and apply migrations")
    common.add_json(init)
    init.set_defaults(handler=handle_init)
    migrate = actions.add_parser("migrate", help="apply pending migrations")
    common.add_json(migrate)
    migrate.set_defaults(handler=handle_migrate)
    check = actions.add_parser("check", help="verify schema and audit chain")
    common.add_json(check)
    check.set_defaults(handler=handle_check)
    backup = actions.add_parser("backup", help="write a consistent copy")
    backup.add_argument("destination")
    common.add_json(backup)
    backup.set_defaults(handler=handle_backup)
    restore = actions.add_parser("restore", help="replace the database from a copy")
    restore.add_argument("source")
    restore.add_argument("--force", action="store_true")
    common.add_json(restore)
    restore.set_defaults(handler=handle_restore)

    settings = subparsers.add_parser("settings", help="configuration values")
    settings_actions = settings.add_subparsers(dest="settings_command", required=True)
    listing = settings_actions.add_parser("list", help="show every setting")
    common.add_json(listing)
    listing.set_defaults(handler=handle_settings_list)
    change = settings_actions.add_parser("set", help="change one setting")
    change.add_argument("key")
    change.add_argument("value")
    common.add_json(change)
    change.set_defaults(handler=handle_settings_set)

    audit = subparsers.add_parser("audit", help="the audit trail")
    audit_actions = audit.add_subparsers(dest="audit_command", required=True)
    verify = audit_actions.add_parser("verify", help="re-walk the hash chain")
    common.add_json(verify)
    verify.set_defaults(handler=handle_audit_verify)
    show = audit_actions.add_parser("show", help="recent entries")
    show.add_argument("--limit", type=int, default=20)
    common.add_json(show)
    show.set_defaults(handler=handle_audit_show)

    diag = subparsers.add_parser("diag", help="diagnostics")
    diag_actions = diag.add_subparsers(dest="diag_command", required=True)
    health = diag_actions.add_parser("health", help="is this database usable?")
    common.add_json(health)
    health.set_defaults(handler=handle_health)
    metrics = diag_actions.add_parser("metrics", help="operational counters")
    metrics.add_argument(
        "--format",
        choices=["text", "prometheus"],
        default="text",
        help="plain counters or Prometheus exposition format",
    )
    common.add_json(metrics)
    metrics.set_defaults(handler=handle_metrics)

    serve = subparsers.add_parser("serve", help="serve health and metrics over HTTP")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    serve.set_defaults(handler=handle_serve)

    verify = diag_actions.add_parser("verify-backup", help="check a backup file before trusting it")
    verify.add_argument("path", metavar="FILE")
    common.add_json(verify)
    verify.set_defaults(handler=handle_verify_backup)

    version = subparsers.add_parser("version", help="print the version")
    common.add_json(version)
    version.set_defaults(handler=handle_version)


def _upgrade(ctx: CliContext, database: Database) -> list[int]:
    instant = ctx.clock.now()
    return apply_migrations(
        database, applied_at=format_instant(instant), business_day=ctx.clock.local(instant).date()
    )


def _upgrade_notices(database: Database, version: int) -> dict[str, list[str]]:
    notices = [
        f"{number}: day of void not recorded"
        for number in (undated_withdrawals(database) if version >= 35 else [])
    ]
    terms = pricing.migration_notices(database) if version >= 36 else []
    return {key: rows for key, rows in (("notices", notices), ("term_notices", terms)) if rows}


def _summary(message: str, notices: dict[str, list[str]]) -> str:
    return "\n".join([message, *(line for rows in notices.values() for line in rows)])


def handle_init(ctx: CliContext, _args: argparse.Namespace) -> int:
    applied = _upgrade(ctx, ctx.database)
    version = schema_version(ctx.database)
    notices = _upgrade_notices(ctx.database, version)
    ctx.emit(
        {
            "path": str(ctx.database.path) if ctx.database.path else None,
            "applied": applied,
            "schema_version": version,
            **notices,
        },
        _summary(f"database ready at {ctx.database.path} (schema {version})", notices),
    )
    return 0


def handle_migrate(ctx: CliContext, _args: argparse.Namespace) -> int:
    applied = _upgrade(ctx, ctx.database)
    version = schema_version(ctx.database)
    notices = _upgrade_notices(ctx.database, version)
    summary = f"applied {len(applied)} migration(s); schema {version}"
    ctx.emit({"applied": applied, "schema_version": version, **notices}, _summary(summary, notices))
    return 0


def handle_check(ctx: CliContext, _args: argparse.Namespace) -> int:
    version = schema_version(ctx.database)
    report = verify_chain(ctx.database)
    integrity = str(ctx.database.scalar("PRAGMA integrity_check"))
    references = check_references(ctx.database)
    healthy = (
        report.intact and references.intact and integrity == "ok" and version == len(MIGRATIONS)
    )
    ctx.emit(
        {
            "schema_version": version,
            "expected_schema_version": len(MIGRATIONS),
            "integrity": integrity,
            "audit": {
                "entries": report.entries,
                "intact": report.intact,
                "first_broken_id": report.first_broken_id,
            },
            "references": {
                "dangling": len(references.rows),
                "by_table": references.by_table,
            },
            "ok": healthy,
        },
        "\n".join(
            [
                f"schema {version} of {len(MIGRATIONS)}",
                f"integrity: {integrity}",
                report.describe(),
                references.describe(),
                "ok" if healthy else "PROBLEMS FOUND",
            ]
        ),
    )
    return 0 if healthy else 1


def handle_backup(ctx: CliContext, args: argparse.Namespace) -> int:
    destination = Path(args.destination).expanduser()
    if destination.exists():
        raise InputError(
            "the backup destination already exists",
            hint="pick a new filename; Rotessa never overwrites a backup",
            context={"path": str(destination)},
        )
    if ctx.database.path is None:
        raise InputError("an in-memory database cannot be backed up to a file")
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(str(destination))
    try:
        ctx.database.connection.backup(target)
    finally:
        target.close()
    destination.chmod(0o600)
    size = destination.stat().st_size
    permissions = "Windows ACL" if os.name == "nt" else "mode 0600"
    ctx.emit(
        {"path": str(destination), "bytes": size},
        f"backup written to {destination} ({size} bytes, {permissions})",
    )
    return 0


def handle_restore(ctx: CliContext, args: argparse.Namespace) -> int:
    source = Path(args.source).expanduser()
    if not source.exists():
        raise InputError("no backup at that path", context={"path": str(source)})
    if ctx.database.path is None:
        raise InputError("restoring into an in-memory database is not supported")
    if ctx.database.path.exists() and not args.force:
        raise InputError(
            "the target database already exists",
            hint="pass --force to replace it, having taken a backup first",
            context={"path": str(ctx.database.path)},
        )
    check = sqlite3.connect(str(source))
    try:
        integrity = str(check.execute("PRAGMA integrity_check").fetchone()[0])
        if integrity != "ok":
            raise StorageError(
                "the backup file is not a healthy database",
                context={"path": str(source), "integrity": integrity},
            )
        versions = [
            int(row[0])
            for row in check.execute("SELECT version FROM schema_migrations ORDER BY version")
        ]
    except sqlite3.Error as exc:
        raise StorageError(
            "the backup file is not a Rotessa database",
            context={"path": str(source), "reason": str(exc)},
        ) from exc
    finally:
        check.close()
    if versions and max(versions) > len(MIGRATIONS):
        raise StorageError(
            "the backup comes from a newer build",
            hint="upgrade Rotessa before restoring it",
            context={"backup_version": str(max(versions))},
        )
    ctx.database.close()
    shutil.copyfile(source, ctx.database.path)
    ctx.database.path.chmod(0o600)
    with Database.open(ctx.database.path) as restored:
        applied = _upgrade(ctx, restored)
        notices = _upgrade_notices(restored, schema_version(restored))
    summary = f"restored {ctx.database.path}; applied {len(applied)} migration(s)"
    ctx.emit(
        {"path": str(ctx.database.path), "migrated": applied, **notices}, _summary(summary, notices)
    )
    return 0


def handle_settings_list(ctx: CliContext, _args: argparse.Namespace) -> int:
    values = all_settings(ctx.database)
    ctx.emit(values, render.table(["Key", "Value"], [[k, v] for k, v in values.items()]))
    return 0


def handle_settings_set(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.key not in DEFAULT_SETTINGS:
        raise InputError(
            "unknown setting",
            hint="known settings: " + ", ".join(sorted(DEFAULT_SETTINGS)),
            context={"key": args.key},
        )
    set_setting(
        ctx.database,
        args.key,
        args.value,
        updated_at=format_instant(ctx.clock.now()),
        effective_from=ctx.clock.today(),
    )
    ctx.emit({args.key: args.value}, f"{args.key} = {args.value}")
    return 0


def handle_audit_verify(ctx: CliContext, _args: argparse.Namespace) -> int:
    report = verify_chain(ctx.database)
    ctx.emit(
        {
            "entries": report.entries,
            "intact": report.intact,
            "first_broken_id": report.first_broken_id,
        },
        report.describe(),
    )
    return 0 if report.intact else 1


def handle_audit_show(ctx: CliContext, args: argparse.Namespace) -> int:
    entries = list(reversed(recent(ctx.database, limit=args.limit)))
    rows = [
        [entry.ts.isoformat(), entry.actor, entry.action, entry.entity, entry.entity_id[:12]]
        for entry in entries
    ]
    ctx.emit(
        [
            {
                "id": entry.id,
                "ts": entry.ts.isoformat(),
                "actor": entry.actor,
                "action": entry.action,
                "entity": entry.entity,
                "entity_id": entry.entity_id,
                "detail": dict(entry.detail),
            }
            for entry in entries
        ],
        render.table(["When", "Actor", "Action", "Entity", "Id"], rows) if rows else "No entries.",
    )
    return 0


def handle_health(ctx: CliContext, _args: argparse.Namespace) -> int:
    version = schema_version(ctx.database)
    report = verify_chain(ctx.database)
    writable = True
    try:
        ctx.database.execute("SELECT 1")
    except StorageError:
        writable = False
    healthy = report.intact and writable and version == len(MIGRATIONS)
    ctx.emit(
        {
            "status": "healthy" if healthy else "degraded",
            "schema_version": version,
            "audit_intact": report.intact,
            "database_writable": writable,
        },
        "healthy" if healthy else "degraded",
    )
    return 0 if healthy else 1


def handle_metrics(ctx: CliContext, args: argparse.Namespace) -> int:
    values = counters(ctx.database)
    if args.format == "prometheus":
        ctx.emit(values, render_prometheus(values))
        return 0
    short = {name.removeprefix("rotessa_"): value for name, value in values.items()}
    ctx.emit(short, "\n".join(f"{name}: {value}" for name, value in short.items()))
    return 0


def handle_verify_backup(ctx: CliContext, args: argparse.Namespace) -> int:
    """Open a backup the way a restore would, and report what it holds.

    A backup nobody has opened is a hope. This reads the copy without touching
    the live database, and answers the three questions a restore depends on:
    is the file a database, is it the schema this build understands, and does
    its audit chain still verify.
    """
    path = Path(args.path).expanduser()
    if not path.exists():
        raise InputError(
            "there is no file at that path",
            context={"path": str(path)},
        )
    with Database.open(path, readonly=True) as backup:
        report = verify_chain(backup)
        version = schema_version(backup)
        integrity = str(backup.scalar("PRAGMA integrity_check"))
        entries = backup.scalar_int("SELECT count(*) FROM audit_log")
    healthy = report.intact and integrity == "ok" and version == len(MIGRATIONS)
    ctx.emit(
        {
            "path": str(path),
            "schema_version": version,
            "expected_schema_version": len(MIGRATIONS),
            "integrity": integrity,
            "audit_entries": entries,
            "audit_intact": report.intact,
            "ok": healthy,
        },
        "\n".join(
            [
                f"{path}",
                f"schema {version} of {len(MIGRATIONS)}, integrity {integrity}",
                report.describe(),
                "ready to restore" if healthy else "do not restore this file",
            ]
        ),
    )
    return 0 if healthy else 1


def handle_serve(ctx: CliContext, args: argparse.Namespace) -> int:
    if not 1 <= args.port <= 65_535:
        raise InputError(
            "the port must be between 1 and 65535",
            context={"field": "port", "value": str(args.port)},
        )
    ctx.emit(
        {
            "serving": f"http://{args.host}:{args.port}",
            "endpoints": ["/healthz", "/readyz", "/metrics"],
        },
        f"serving health and metrics on http://{args.host}:{args.port}",
    )
    service.serve(ctx.database, host=args.host, port=args.port)
    return 0


def handle_version(ctx: CliContext, _args: argparse.Namespace) -> int:
    ctx.emit(
        {"version": __version__, "schema_version": schema_version(ctx.database)},
        f"rotessa {__version__} (schema {schema_version(ctx.database)})",
    )
    return 0
