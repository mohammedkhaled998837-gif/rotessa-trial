"""Commands that read the operation back: cover, missed visits, money owed.

Reporting is separated from the commands that change money, because a report is
read-only and the two answer different questions at different moments of the
month.
"""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import absence as absence_command
from rotessa.cli.commands import absence_reasons as absence_reasons_command
from rotessa.cli.commands import cancellations as cancellation_command
from rotessa.cli.commands import client_delivery as client_delivery_command
from rotessa.cli.commands import client_density as client_density_command
from rotessa.cli.commands import client_mix as client_mix_command
from rotessa.cli.commands import common, operational_reports, reporting_consistency
from rotessa.cli.commands import complaint_outcomes as complaint_outcomes_command
from rotessa.cli.commands import incident_mix as incident_mix_command
from rotessa.cli.commands import money_views as money_views_command
from rotessa.cli.commands import plan_churn as plan_churn_command
from rotessa.cli.commands import reporting_money as money_report
from rotessa.cli.commands import roster as roster_command
from rotessa.cli.commands import round_size as round_size_command
from rotessa.cli.commands import short_visits as short_visits_command
from rotessa.cli.commands import skill_gap as skill_gap_command
from rotessa.cli.commands import supervision as supervision_command
from rotessa.cli.commands import task_mix as task_mix_command
from rotessa.cli.commands import training as training_command
from rotessa.cli.commands import training_by_course as training_course_command
from rotessa.cli.commands import visit_gaps as visit_gaps_command
from rotessa.cli.commands import visits_by_week as visits_by_week_command
from rotessa.cli.commands import weekday_demand as weekday_demand_command
from rotessa.cli.context import CliContext
from rotessa.cli.render import cash as cash_render
from rotessa.cli.render import collection as collection_render
from rotessa.cli.render import money_csv
from rotessa.domain import (
    complaint_reports,
    compliance,
    money_reports,
    payroll,
    reports,
)
from rotessa.domain import coverage as cover_service
from rotessa.domain import incidents as incident_service
from rotessa.domain import peep as peep_service
from rotessa.domain import provision as provision_rules
from rotessa.domain.continuity import continuity_report
from rotessa.domain.reports import reviews_due
from rotessa.pack import build as build_pack
from rotessa.pack import write as write_pack


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    report = subparsers.add_parser("report", help="operational reporting")
    actions = report.add_subparsers(dest="command", required=True)
    common.add_window(actions, "cover", "scheduled versus covered visits", handle_cover)
    week = actions.add_parser("visits-by-weekday", help="the shape of the week in visits")
    week.add_argument("--from", dest="start", required=True, type=common.iso_date)
    week.add_argument("--to", dest="end", required=True, type=common.iso_date)
    week.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(week)
    week.set_defaults(handler=weekday_demand_command.handle_weekday_demand)
    common.add_window(actions, "missed", "missed visits and their reasons", handle_missed)
    visits_by_week_command.register(actions)
    visit_gaps_command.register(actions)
    round_size_command.register(actions)
    operational_reports.register(actions)
    reporting_consistency.register(actions)
    training_course_command.register(actions)
    client_density_command.register(actions)
    client_mix_command.register(actions)
    away = actions.add_parser("absence-reasons", help="why carers are away, and the days it cost")
    away.add_argument("--from", dest="start", required=True, type=common.iso_date)
    away.add_argument("--to", dest="end", required=True, type=common.iso_date)
    away.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(away)
    away.set_defaults(handler=absence_reasons_command.handle_absence_reasons)
    endings = actions.add_parser(
        "complaints-by-outcome", help="how the complaints a period took in ended"
    )
    endings.add_argument("--from", dest="start", required=True, type=common.iso_date)
    endings.add_argument("--to", dest="end", required=True, type=common.iso_date)
    endings.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(endings)
    endings.set_defaults(handler=complaint_outcomes_command.handle_complaint_outcomes)
    mix = actions.add_parser(
        "incidents-by-type", help="what kinds of incident happen, and how serious"
    )
    mix.add_argument("--from", dest="start", required=True, type=common.iso_date)
    mix.add_argument("--to", dest="end", required=True, type=common.iso_date)
    mix.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(mix)
    mix.set_defaults(handler=incident_mix_command.handle_incident_mix)
    short = actions.add_parser(
        "short-visits", help="visits that delivered materially less than booked"
    )
    short.add_argument("--from", dest="start", required=True, type=common.iso_date)
    short.add_argument("--to", dest="end", required=True, type=common.iso_date)
    short.add_argument("--csv", action="store_true", help="print the table as CSV")
    short.add_argument("--by-carer", action="store_true", help="add the short visits up per carer")
    common.add_json(short)
    short.set_defaults(handler=short_visits_command.handle_short_visits)
    skill_gap_command.register(actions)
    cancelled = actions.add_parser("cancellations", help="visits called off in advance, and why")
    cancelled.add_argument("--from", dest="start", required=True, type=common.iso_date)
    cancelled.add_argument("--to", dest="end", required=True, type=common.iso_date)
    cancelled.add_argument("--csv", action="store_true", help="print the table as CSV")
    cancelled.add_argument(
        "--by-reason", action="store_true", help="add the cancellations up by the reason given"
    )
    cancelled.add_argument(
        "--by-client", action="store_true", help="add the cancellations up per client"
    )
    common.add_json(cancelled)
    cancelled.set_defaults(handler=cancellation_command.handle_cancellations)
    mixed = actions.add_parser("task-mix", help="what the delivered care consisted of")
    mixed.add_argument("--from", dest="start", required=True, type=common.iso_date)
    mixed.add_argument("--to", dest="end", required=True, type=common.iso_date)
    mixed.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(mixed)
    mixed.set_defaults(handler=task_mix_command.handle_task_mix)
    rewritten = actions.add_parser("plan-churn", help="how often a client's care plan is rewritten")
    rewritten.add_argument("--from", dest="start", required=True, type=common.iso_date)
    rewritten.add_argument("--to", dest="end", required=True, type=common.iso_date)
    rewritten.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(rewritten)
    rewritten.set_defaults(handler=plan_churn_command.handle_plan_churn)
    common.add_window(actions, "utilisation", "delivered against contracted", handle_utilisation)
    served = actions.add_parser(
        "client-delivery", help="what each client's plan asks for against what arrived"
    )
    served.add_argument("--from", dest="start", required=True, type=common.iso_date)
    served.add_argument("--to", dest="end", required=True, type=common.iso_date)
    served.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(served)
    served.set_defaults(handler=client_delivery_command.handle_client_delivery)
    common.add_window(actions, "continuity", "visits kept with the usual carer", handle_continuity)
    retention_ageing = actions.add_parser(
        "retention-ageing", help="retention held, by how long it has been held"
    )
    retention_ageing.add_argument("--as-of", type=common.iso_date)
    retention_ageing.add_argument("--funder", metavar="REF", help="only this funder's retention")
    retention_ageing.add_argument(
        "--by-funder", action="store_true", help="add the held retention up per funder"
    )
    retention_ageing.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(retention_ageing)
    retention_ageing.set_defaults(handler=handle_retention_ageing)
    dispute_ageing = actions.add_parser(
        "dispute-ageing", help="open funder disputes by how long they have been open"
    )
    dispute_ageing.add_argument("--as-of", type=common.iso_date)
    dispute_ageing.add_argument("--funder", metavar="REF", help="only this funder's arguments")
    dispute_ageing.add_argument("--csv", action="store_true", help="print the table as CSV")
    dispute_ageing.add_argument(
        "--by-funder", action="store_true", help="add the held money up per funder"
    )
    dispute_ageing.add_argument(
        "--by-month", action="store_true", help="group the disputes by month"
    )
    common.add_json(dispute_ageing)
    dispute_ageing.set_defaults(handler=handle_dispute_ageing)
    reviews = actions.add_parser("reviews", help="care plan reviews that are due")
    reviews.add_argument("--as-of", type=common.iso_date)
    common.add_json(reviews)
    reviews.set_defaults(handler=handle_reviews)
    common.add_window(
        actions, "lateness", "visits that started after their window", handle_lateness
    )
    common.add_window(
        actions, "notes", "completed visits with nothing written about them", handle_notes
    )
    common.add_window(actions, "compliance", "the period's compliance picture", handle_compliance)
    incidents = actions.add_parser("incidents", help="incidents still open, and their late actions")
    incidents.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(incidents)
    incidents.set_defaults(handler=handle_open_incidents)
    payroll_open = actions.add_parser("payroll", help="pay runs nobody has paid yet")
    payroll_open.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(payroll_open)
    payroll_open.set_defaults(handler=handle_unpaid_pay)
    complaints_open = actions.add_parser("complaints", help="open complaints and what is late")
    complaints_open.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(complaints_open)
    complaints_open.set_defaults(handler=handle_open_complaints)
    access = actions.add_parser("access", help="clients with no door note or emergency contact")
    common.add_json(access)
    access.set_defaults(handler=handle_access)
    supervision_due = actions.add_parser(
        "supervision", help="carers with a supervision missing, late or falling due"
    )
    supervision_due.add_argument("--as-of", dest="as_of", type=common.iso_date)
    supervision_due.add_argument(
        "--within",
        dest="within_days",
        type=int,
        default=14,
        metavar="DAYS",
        help="how far ahead counts as falling due (default 14)",
    )
    common.add_json(supervision_due)
    supervision_due.set_defaults(handler=handle_supervision)
    absence_due = actions.add_parser(
        "absence", help="carers away now, and absences still owing an interview"
    )
    absence_due.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(absence_due)
    absence_due.set_defaults(handler=handle_absence)
    training_gaps = actions.add_parser(
        "training", help="mandatory courses a carer has not done or has let lapse"
    )
    training_gaps.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(training_gaps)
    training_gaps.set_defaults(handler=handle_training)
    uncovered = actions.add_parser(
        "uncovered", help="visits nobody is on, with the one reason that explains each"
    )
    uncovered.add_argument("--from", dest="start", required=True, type=common.iso_date)
    uncovered.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_json(uncovered)
    uncovered.set_defaults(handler=handle_uncovered)
    peep_due = actions.add_parser(
        "peep", help="active clients with no evacuation plan, or a stale one"
    )
    peep_due.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(peep_due)
    peep_due.set_defaults(handler=handle_peep)
    moved = actions.add_parser("client-movement", help="who is on the books, month by month")
    moved.add_argument("--from", dest="start", required=True, type=common.iso_date)
    moved.add_argument("--to", dest="end", required=True, type=common.iso_date)
    moved.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(moved)
    moved.set_defaults(handler=roster_command.handle_client_movement)
    money_report.register(actions)
    pack = actions.add_parser("pack", help="write the inspection pack for a period")
    pack.add_argument("--from", dest="start", required=True, type=common.iso_date)
    pack.add_argument("--to", dest="end", required=True, type=common.iso_date)
    pack.add_argument("--out", dest="directory", required=True, metavar="DIR")
    pack.add_argument("--force", action="store_true", help="write into a directory that has files")
    common.add_json(pack)
    pack.set_defaults(handler=handle_pack)


def handle_compliance(ctx: CliContext, args: argparse.Namespace) -> int:
    summary = compliance.summarise(ctx.database, start=args.start, end=args.end)
    ctx.emit(render.compliance_payload(summary), render.compliance_text(summary))
    return 0


def handle_cover(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = reports.cover(ctx.database, start=args.start, end=args.end)
    text = render.table(
        ["Client", "Scheduled", "Covered", "Completed", "Missed", "Cover"],
        [
            [
                row.client_reference,
                str(row.scheduled),
                str(row.covered),
                str(row.completed),
                str(row.missed),
                f"{row.cover_bp / 100:.1f}%",
            ]
            for row in rows
        ]
        or [["(none)", "0", "0", "0", "0", "0.0%"]],
    )
    return common.emit_listing(
        ctx,
        [render.cover_payload(row) for row in rows],
        text,
    )


def handle_missed(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = reports.missed(ctx.database, start=args.start, end=args.end)
    text = render.table(
        ["Date", "Window", "Client", "Reason"],
        [[row.visit_date.isoformat(), row.window, row.client_reference, row.reason] for row in rows]
        or [["(none)", "", "", "no missed visits"]],
    )
    return common.emit_listing(
        ctx,
        [render.missed_payload(row) for row in rows],
        text,
        status=0 if not rows else 1,
    )


def handle_utilisation(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = reports.utilisation(ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone())
    text = render.table(
        ["Carer", "Visits", "Delivered", "Contracted", "Utilisation"],
        [
            [
                row.carer_reference,
                str(row.visits),
                str(row.delivered_minutes),
                str(row.contracted_minutes),
                f"{row.utilisation_bp / 100:.1f}%",
            ]
            for row in rows
        ]
        or [["(none)", "0", "0", "0", "0.0%"]],
    )
    return common.emit_listing(
        ctx,
        [render.utilisation_payload(row) for row in rows],
        text,
    )


def handle_continuity(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = continuity_report(ctx.database, start=args.start, end=args.end)
    text = render.table(
        ["Client", "Visits", "Usual carer", "Continuity"],
        [
            [
                row.client_reference,
                str(row.visits),
                str(row.with_usual_carer),
                f"{row.continuity_bp / 100:.1f}%",
            ]
            for row in rows
        ]
        or [["(none)", "0", "0", "0.0%"]],
    )
    return common.emit_listing(
        ctx,
        [render.continuity_payload(row) for row in rows],
        text,
    )


def handle_reviews(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = reviews_due(ctx.database, as_of=as_of)
    text = render.table(
        ["Client", "Plan", "Review due", "Days overdue"],
        [
            [
                row.client_reference,
                f"v{row.plan_version}",
                row.review_due_on.isoformat(),
                str(row.days_overdue),
            ]
            for row in rows
        ]
        or [["(none)", "", "", "no reviews due"]],
    )
    return common.emit_listing(
        ctx,
        [
            {
                "client": row.client_reference,
                "plan_version": row.plan_version,
                "review_due_on": row.review_due_on.isoformat(),
                "days_overdue": row.days_overdue,
            }
            for row in rows
        ],
        text,
        status=0 if not rows else 1,
    )


def handle_pack(ctx: CliContext, args: argparse.Namespace) -> int:
    """Write the inspection pack and report what landed on disk."""
    from pathlib import Path

    pack_files = build_pack(ctx.database, start=args.start, end=args.end)
    directory = Path(args.directory).expanduser()
    manifest = write_pack(
        pack_files,
        directory,
        start=args.start,
        end=args.end,
        force=args.force,
    )
    rows = sum(pack_file.data_rows for pack_file in pack_files)
    ctx.emit(
        {
            "directory": str(directory),
            "manifest": str(manifest),
            "files": [pack_file.name for pack_file in pack_files],
            "rows": rows,
        },
        f"inspection pack written to {directory} "
        f"({len(pack_files)} files, {rows} rows; manifest {manifest.name})",
    )
    return 0


def handle_lateness(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = reports.lateness(ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone())
    ctx.emit([render.late_payload(row) for row in rows], render.late_text(rows))
    return 0


def handle_notes(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = reports.without_notes(ctx.database, start=args.start, end=args.end)
    ctx.emit([render.unnoted_payload(row) for row in rows], render.unnoted_text(rows))
    return 0


def handle_access(ctx: CliContext, _args: argparse.Namespace) -> int:
    rows = reports.access_gaps(ctx.database)
    ctx.emit([render.access_gap_payload(row) for row in rows], render.access_gaps_text(rows))
    return 1 if rows else 0


def handle_peep(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of if args.as_of is not None else ctx.clock.today()
    rows = peep_service.gaps(ctx.database, as_of=as_of)
    ctx.emit([render.peep_state_payload(row) for row in rows], render.peep_states_text(rows))
    return 1 if rows else 0


def handle_uncovered(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = cover_service.shortfalls(ctx.database, start=args.start, end=args.end)
    ctx.emit([render.shortfall_payload(row) for row in rows], render.shortfalls_text(rows))
    return 1 if rows else 0


def handle_training(ctx: CliContext, args: argparse.Namespace) -> int:
    return training_command.report_matrix(ctx, as_of=args.as_of)


def handle_absence(ctx: CliContext, args: argparse.Namespace) -> int:
    return absence_command.report_due(ctx, as_of=args.as_of)


def handle_supervision(ctx: CliContext, args: argparse.Namespace) -> int:
    return supervision_command.report_due(ctx, as_of=args.as_of, within_days=args.within_days)


def handle_open_incidents(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of if args.as_of is not None else ctx.clock.today()
    rows = incident_service.open_incidents(ctx.database, as_of=as_of)
    ctx.emit([render.open_incident_payload(row) for row in rows], render.open_incidents_text(rows))
    late = any(
        row.days_open > incident_service.OPEN_INCIDENT_DAYS or row.actions_overdue for row in rows
    )
    return 1 if late else 0


def handle_open_complaints(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of if args.as_of is not None else ctx.clock.today()
    rows = complaint_reports.open_complaints(ctx.database, as_of=as_of)
    ctx.emit([render.complaint_age_payload(row) for row in rows], render.complaint_ages_text(rows))
    late = any(row.acknowledge_overdue or row.respond_overdue for row in rows)
    return 1 if late else 0


def handle_unpaid_pay(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of if args.as_of is not None else ctx.clock.today()
    report = payroll.open_payroll(ctx.database, as_of=as_of)
    payload = [render.unpaid_pay_payload(run) for run in report.overdue]
    ctx.emit(payload, render.unpaid_pay_text(report))
    return 1 if report.overdue else 0


def handle_dispute_ageing(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    if args.by_funder:
        return money_views_command.handle_disputes_by_funder(ctx, args)
    if args.by_month:
        return money_views_command.handle_disputes_by_month(ctx, args)
    rows = money_reports.dispute_ageing(ctx.database, as_of=as_of, funder_reference=args.funder)
    held = sum(row.held_cents for row in rows)
    payload = [
        {"band": row.label, "disputes": row.disputes, "held_cents": row.held_cents} for row in rows
    ]
    text = (
        money_csv.dispute_ageing_csv(rows)
        if args.csv
        else collection_render.dispute_ageing_text(rows, held)
    )
    ctx.emit(payload, text)
    return 0


def handle_retention_ageing(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    if args.by_funder:
        return money_views_command.handle_retention_by_funder(ctx, args)
    rows = provision_rules.retention_ageing(ctx.database, as_of=as_of, funder_reference=args.funder)
    retained = sum(row.retained_cents for row in rows)
    payload = [
        {"held_for": row.label, "invoices": row.invoices, "retained_cents": row.retained_cents}
        for row in rows
    ]
    text = cash_render.retention_ageing_text(rows, retained)
    if args.csv:
        text = money_csv.retention_ageing_csv(rows)
    ctx.emit(payload, text)
    return 0
