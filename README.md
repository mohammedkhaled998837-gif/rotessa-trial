# Rotessa

Rota and billing operations for a home-care agency. Rotessa turns care plans
into visits, visits into a rota that respects carers' hours and skills, and
completed visits into funder invoices and carer pay.

## Why it exists

A care agency is a scheduling problem with money attached. Each client has a
care plan that says what must happen, on which days, in which time window, for
how many minutes. Each carer has skills, a contracted maximum and days they
cannot work. Each funder pays an hourly rate and caps the minutes it will fund.
Miss a visit and it is a compliance incident; pay for a visit nobody delivered
and it is fraud; double-book a carer and someone is left without care.

Rotessa holds those constraints in one place.

## What it covers

- **Clients and plans** - closing a client is refused while visits are still on
  the books, because closing first and cancelling later is how a missed visit
  nobody noticed gets created.
- **Plans to visits** - a care plan generates dated visits over a rota period,
  each with its window, duration, task and required skill. Generation is
  idempotent and never silently skips a day.
- **Cover** - assignment refuses a carer without the skill, a carer on leave, a
  carer already in an overlapping visit, and a carer past their contracted
  hours for the week. `visit alternatives` answers "who can take this one, and
  why can't Nadia?" for a single visit. `rota propose` shows what cover would decide without
  writing any of it, so "can we staff next week?" has an answer before it is a
  commitment. `rota cover` reports every visit it could not place, and
  `rota gaps` lists each uncovered visit with the one reason nobody could take
  it, exiting non-zero so a morning check fails loudly.
- **The visit itself** - assigned, started, completed with the minutes actually
  delivered, or missed with a reason. Completed and missed are the only two
  endings, and the difference is money and compliance.
- **Money** - funder invoices priced from completed visits at the rate in
  force on the day each visit was delivered, so a mid-contract uplift prices
  the care after it and never reprices what came before. The funded-minute cap
  is applied week by week. Minutes beyond the cap are delivered care that
  cannot be billed, so they appear on the invoice at zero value and in the
  report, never trimmed.
- **Clearances** - a carer holds a background check, a right-to-work record, a
  first-aid certificate: each one has the day it was issued and the day it
  lapses. `credential expiring` lists what has lapsed, what is not on record and
  what lapses in the next 30 days, worst first, and exits non-zero when
  something has lapsed. A lapsed background check or right-to-work record stops that carer
  being offered a visit or assigned to one; a lapsed first-aid certificate is
  reported and does not take care off the road. A carer with no record at all
  keeps working, because a paper register has to be typed in before it can be
  believed.
- **Training** - every carer is held against four mandatory courses, with the
  day each certificate lapses: `training matrix` shows every cell, `report
  training` fails while anything is missing or lapsed, and `training renewals`
  lists what is about to run out.
- **Returned medicine** - stock that came back is recorded once with the reason,
  the quantity and the person who took it: `medicine disposal` is the period's
  trail, and the pack carries it.
- **Evacuation plans** - every client has a plan for getting out: the exits, the
  key, whether they live alone, who to ring and what their movement needs are.
  `client show` carries it, `report peep` fails while any active client has none
  or one older than a year, and `report compliance` counts both.
- **Uncovered visits** - `report uncovered` names one reason per visit nobody is
  on rather than one per carer, and `report compliance` counts the visits a
  lapsed certificate kept off the rota.
- **Evidence, not labels** - a visit line asks for a skill, and a carer whose
  certificate for it has lapsed or was never recorded cannot be assigned that
  visit: the refusal names the course and the day it ran out.
- **Sickness and return to work** - an absence is recorded with its kind and its
  dates, and a week or more away cannot be closed without the return-to-work
  interview: `report absence` fails while one is owed, and three absences in a
  year are reported as a pattern.
- **Supervision** - every carer has a supervision on a rhythm, and the date the
  next one falls due is a column rather than a memory: `supervision due` and
  `report supervision` list who is missing one, whose is late, and whose is
  coming up, failing while anything is missing or overdue.
- **Paying carers** - a pay run is a calculation until `pay paid` records the
  transfer; after that it cannot be voided, and `report payroll` chases anything
  still unpaid past the grace period.
- **Complaints** - a complaint is recorded on the day it arrives and runs on a
  clock: three days to acknowledge, twenty-eight to answer, with
  `report complaints` failing the weekly check when either has run out.
- **Incident follow-up** - an incident is not a note, it is a job: actions with
  owners and due dates, and a close that is refused until every action is done.
  `report incidents` lists what is still open and what is late.
- **Getting in** - a client's door note, pets and emergency contact live on the
  record: the day sheet carries them, the pack carries them, and
  `report access` fails loudly while any active client is missing one.
- **Short visits** - closing a visit that delivered materially less than it was
  booked for needs a note saying why, so the invoice never carries a gap nobody
  explained.
- **Missing notes** - `report notes` lists the completed visits with nothing
  written about them, which is the half of the record an inspection reads.
- **Late starts** - `report lateness` lists the visits that began after their
  window closed, worst first, kept apart from missed visits because the care did
  happen.
- **Care pauses** - a client in hospital has their care paused for a stretch of
  days: no visits are generated inside it, and a visit that lands inside one is
  refused with the reason and the day care resumes.
- **Chasing money** - `invoice remind` records a reminder against an unpaid
  invoice, one per day, on an invoice that has actually been issued.
- **Published weeks** - a week of rota is published to the carers, and after
  that a move or a cancellation needs `--after-publish`, because the tool cannot
  un-tell a carer who arranged childcare around the rota it sent.
- **Weekly patterns** - a carer who never works Tuesdays is a pattern, not
  leave: it repeats, the rota respects it, and an uncovered visit says whether
  the carer was on leave or simply never works that day.
- **Contracts** - a funder contract opens and closes, and closing is refused
  while clients are still active under it or a draft invoice is waiting. The
  final invoice for care already delivered still goes out after the close.
- **Risk register** - a fall risk, a handling need, a nutrition concern: each
  one is a dated assessment with the day its review falls due, and a review
  keeps the assessment it replaces. A high handling risk makes the handling
  skill mandatory on every visit to that client, so the rota refuses a carer who
  has not been trained for it.
- **Visit notes** - what the carer saw: the client had not eaten, the door was
  unlocked, the bruise was new. A note can only be written on a visit that has
  started, missed visits included, and it is never edited: a correction is
  another note.
- **Inspection pack** - `report pack` writes the period's pages into one
  directory as CSV plus a manifest with a SHA-256 per file, so what a manager
  hands over can be checked against what was taken.
- **Incidents** - a fall, a medication error, a safeguarding concern: what
  happened, when, how serious, and what was done. An incident can point at the
  visit it happened on but does not need one, and a category without a sentence
  is refused, because a tick box cannot be investigated.
- **Medication** - prescriptions are dated instructions, and every dose gets one
  answer per day: given, refused, withheld or unavailable. `med due` is the
  morning check and exits non-zero when a dose due today has no answer, so a
  gap is seen before an inspector finds it. `med adherence` counts a period by
  client and counts an unanswered dose as a gap, never as given.
- **Plan reviews** - a review supersedes the plan and starts the next version on
  the review day with the lines carried over, so the rota keeps generating
  visits through the review. `plan history` shows every version and why it
  ended.
- **Credit notes** - an issued invoice can be reduced without being voided, and
  every credit says how much, when, why and who agreed it. A settled invoice is
  corrected by a refund, not a credit, so the balance never goes negative.
- **Rate schedule** - a funder's rates are dated rows. `funder rate` adds one
  from a given day, `funder rates` shows the schedule, and an issued invoice
  keeps the money it was issued with.
- **Pay** - carer pay lines from the same completed visits, at each carer's own
  rate, so a minute billed and a minute paid can never come from different
  places, at the pay rate in force on the day each visit was delivered, so a
  mid-period rise never reprices work already done. A run that was wrong is
  voided, not deleted: who withdrew it, when and
  why stays on the row, and the period can then be run again.
- **Reporting** - cover rate, missed visits with reasons, carer utilisation,
  invoice ageing, unfunded minutes, medication adherence, and a funder
  statement: claims, credits and payments over a period with a real opening
  balance and a running one. `report compliance` puts cover, completion,
  medication answers, overdue reviews and unfunded minutes on one page.
- **Operations** - an append-only audit trail with a hash chain, backup and
  restore, migrations, and `rotessa serve`, which answers `/healthz`, `/readyz`
  and `/metrics` over HTTP so a supervisor can see a database that cannot be
  read rather than a process that happens to be alive. Metrics are in
  Prometheus text format, and the container image carries a health check.

## Install

```bash
python -m pip install .
rotessa --help
```

Rotessa needs Python 3.10 or newer. It stores everything in one SQLite file,
created `0600`, whose location comes from `ROTESSA_DB` or `--db`.

## Quick start

```bash
export ROTESSA_DB=./desk.db ROTESSA_ACTOR=coordinator
export ROTESSA_NOW=2026-03-02T09:00:00Z  # example desk only
rotessa db init

rotessa funder add --name "City Council" --rate 24.00 --funded-minutes 120
rotessa client add --name "Ada Mensah" --funder FUN-001 --city Leeds
rotessa plan add CLI-0001 --starts 2026-03-02 --review-due 2026-06-01
rotessa plan line CLI-0001 --weekday mon --from 09:00 --to 11:00 \
    --minutes 60 --task "personal care" --skill moving
rotessa plan review CLI-0001 --on 2026-06-01 --next-due 2026-09-01
rotessa plan history CLI-0001
rotessa carer add --name "Nadia Haddad" --contract 600 --pay 15.00 --skill moving
# A skill is only worth holding if the course behind it is on record, so the
# carer needs the training before the rota will give them the visit.
rotessa training add CAR-0001 --course moving_and_handling --completed 2026-02-02
rotessa carer rate CAR-0001 --from 2026-04-01 --rate 16.50 --note "annual rise"
rotessa carer rates CAR-0001

rotessa rota generate CLI-0001 --from 2026-03-02 --to 2026-03-15
rotessa rota cover --from 2026-03-02 --to 2026-03-15
rotessa rota propose --from 2026-03-02 --to 2026-03-15
rotessa rota gaps --from 2026-03-02 --to 2026-03-15
rotessa visit day --on 2026-03-02
visit_id=$(rotessa visit day --on 2026-03-02 --json | python -c 'import json, sys
print(json.load(sys.stdin)[0]["id"])')
rotessa visit alternatives "$visit_id"

rotessa med add CLI-0001 --name Metformin --dose 500mg --route oral --at 08:00 \
    --from 2026-03-01
rotessa visit start "$visit_id"
rotessa med record "<medication-id>" --outcome given --visit "$visit_id"
rotessa med due --on 2026-03-02
rotessa visit complete "$visit_id" --minutes 60
rotessa funder cap FUN-001 --from 2026-04-01 --funded-minutes 300
rotessa visit correct "$visit_id" --minutes 55 --reason "Signed sheet shows 55 minutes"
rotessa funder rate FUN-001 --from 2026-04-01 --rate 25.50 --note "annual uplift"
rotessa funder rates FUN-001
rotessa invoice build --funder FUN-001 --from 2026-03-01 --to 2026-03-31
rotessa invoice issue INV-2026-00001
rotessa invoice credit INV-2026-00001 --amount 6.00 --reason "short visit"
rotessa invoice credits INV-2026-00001
rotessa funder statement FUN-001 --from 2026-03-01 --to 2026-03-31
rotessa report compliance --from 2026-03-01 --to 2026-03-31
rotessa pay run --from 2026-03-01 --to 2026-03-31
rotessa pay void --from 2026-03-01 --to 2026-03-31 --reason "wrong fortnight"
unset ROTESSA_NOW
```

Use a separate example database and replace `<medication-id>` with the ID from `med add`.
Start on the scheduled local day. Use `--late` only for a late start on that day.
The example corrects the only completed visit on 2 March before invoicing or running pay.
The cap applies per client each week from 1 April. See the
[correction steps](docs/operations.md#weekly-caps-and-delivered-minutes) for care already billed.

Every command accepts `--json`. Exit statuses and error codes are documented in
[docs/exit-codes.md](docs/exit-codes.md).

## Documentation

| Document | Covers |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | layers, module map, transactions, time and money |
| [docs/operations.md](docs/operations.md) | first run, backup and restore, health, month end |
| [docs/exit-codes.md](docs/exit-codes.md) | exit statuses and the error code table |
| [SECURITY.md](SECURITY.md) | what is stored, how it is protected, what is not |
| [CONTRIBUTING.md](CONTRIBUTING.md) | setup, gates, layering rules, commit style |
| [CHANGELOG.md](CHANGELOG.md) | what changed and when |

## Configuration

| Variable | Meaning | Default |
| --- | --- | --- |
| `ROTESSA_DB` | database file | `$XDG_DATA_HOME/rotessa/rotessa.db` |
| `ROTESSA_ACTOR` | actor recorded on every mutation | none; required to write |
| `ROTESSA_SENTRY_DSN` | error reporting endpoint | unset; everything stays local |

See [.env.example](.env.example) for the same list with comments.

The optional `sentry` extra uses `ROTESSA_SENTRY_DSN` when code calls
`report_error()`. The CLI logs command failures locally and does not forward
them automatically.

## Monitoring with Docker Compose

On a new volume, run `docker compose run --rm rotessa db init` first.
Start the service with `docker compose up -d` and check
`http://127.0.0.1:8080/healthz` on the Docker host. Compose publishes port
8080 on loopback only. The server listens on `0.0.0.0` inside the container.

For remote monitoring, put an authenticated HTTPS proxy on the host in front
of `127.0.0.1:8080`. If the proxy runs on another machine, replace
`127.0.0.1:8080:8080` in `docker-compose.yml` with the host's private address
(for example, `192.168.1.10:8080:8080`), restrict access to the proxy and run
`docker compose up -d` again. Anyone who can reach the port can read
`/healthz`, `/readyz` and `/metrics` without signing in, including visit counts
and outstanding balances. See [SECURITY.md](SECURITY.md#monitoring-access).

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
ruff check . && ruff format --check .
mypy
node tools/duplication.mjs . --max-exact 17 --max-blocks 15
```

## Licence

MIT. See [LICENSE](LICENSE).
